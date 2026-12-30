package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"
	"sync"
)

var (
	mlLeadTrackRe = regexp.MustCompile(`^\d+[\.\-\s_]+`)
	mlNoiseRe     = regexp.MustCompile(`(?i)\b(?:320|128|256|192|mp3|flac|hq|hd|kbps|official|audio|video|remix)\b`)
)

type mlItem struct {
	Index  int    `json:"index"`
	Artist string `json:"artist"`
	Title  string `json:"title"`
}

type mlSearchDir struct {
	Dir   string `json:"dir"`
	Label string `json:"label"`
}

type mlReq struct {
	Results    []mlItem      `json:"results"`
	SearchDirs []mlSearchDir `json:"search_dirs"`
}

type mlHit struct {
	ExistingPath   string `json:"existing_path"`
	ExistingSource string `json:"existing_source"`
}

type mlResp struct {
	Success      bool           `json:"success"`
	MatchedCount int            `json:"matched_count"`
	Matches      map[int]mlHit  `json:"matches"`
}

type localEntry struct {
	filePath    string
	sourceLabel string
	normFullFN  string
	normArtist  string
	normTitle   string
	tagArtist   string
	tagTitle    string
}

func parseFilenameParts(fname string) (string, string) {
	stem := strings.TrimSuffix(fname, filepath.Ext(fname))
	stem = mlLeadTrackRe.ReplaceAllString(stem, "")
	stem = strings.ReplaceAll(stem, "_", " ")
	if idx := strings.Index(stem, " - "); idx > 0 {
		return strings.TrimSpace(stem[:idx]), strings.TrimSpace(stem[idx+3:])
	}
	return "", strings.TrimSpace(stem)
}

func normMatchText(s string) string {
	s = mlNoiseRe.ReplaceAllString(s, " ")
	return normalizeDupText(s)
}

func runMatchLibraryStdin() {
	var req mlReq
	if err := json.NewDecoder(os.Stdin).Decode(&req); err != nil {
		fmt.Fprintf(os.Stderr, "invalid json: %v\n", err)
		os.Exit(1)
	}

	type dirFile struct {
		path  string
		label string
	}
	seenDir := map[string]bool{}
	seenFile := map[string]bool{}
	var jobs []dirFile

	for _, sd := range req.SearchDirs {
		clean := strings.TrimSpace(sd.Dir)
		if clean == "" {
			continue
		}
		absDir, err := filepath.Abs(clean)
		if err != nil {
			continue
		}
		dk := strings.ToLower(absDir)
		if seenDir[dk] {
			continue
		}
		st, err := os.Stat(absDir)
		if err != nil || !st.IsDir() {
			continue
		}
		seenDir[dk] = true

		_ = filepath.WalkDir(absDir, func(p string, d os.DirEntry, err error) error {
			if err != nil {
				return nil
			}
			if d.IsDir() {
				name := d.Name()
				if name == ".venv" || name == "node_modules" || name == "__pycache__" || name == "_Duplicates" || name == ".git" {
					return filepath.SkipDir
				}
				return nil
			}
			ext := strings.ToLower(filepath.Ext(d.Name()))
			if !supportedExts[ext] {
				return nil
			}
			absFile, err := filepath.Abs(p)
			if err != nil {
				return nil
			}
			fk := strings.ToLower(absFile)
			if seenFile[fk] {
				return nil
			}
			seenFile[fk] = true
			jobs = append(jobs, dirFile{path: absFile, label: sd.Label})
			return nil
		})
	}

	numWorkers := runtime.NumCPU() * 2
	if numWorkers < 4 {
		numWorkers = 4
	}
	if numWorkers > 32 {
		numWorkers = 32
	}

	jobCh := make(chan dirFile, 256)
	entCh := make(chan localEntry, 256)
	var wg sync.WaitGroup
	for i := 0; i < numWorkers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := range jobCh {
				fname := filepath.Base(j.path)
				fa, ft := parseFilenameParts(fname)
				ext := strings.ToLower(filepath.Ext(j.path))
				var tags TrackTags
				if info, err := os.Stat(j.path); err == nil {
					switch ext {
					case ".mp3":
						tags, _, _ = readMP3(j.path, info.Size(), false)
					case ".flac":
						tags, _, _ = readFLAC(j.path, false)
					case ".m4a", ".mp4":
						tags, _, _ = readMP4(j.path, false)
					}
				}
				entCh <- localEntry{
					filePath:    j.path,
					sourceLabel: j.label,
					normFullFN:  normMatchText(strings.TrimSuffix(fname, filepath.Ext(fname))),
					normArtist:  normMatchText(fa),
					normTitle:   normMatchText(ft),
					tagArtist:   normMatchText(tags.Artist),
					tagTitle:    normMatchText(tags.Title),
				}
			}
		}()
	}

	go func() {
		for _, j := range jobs {
			jobCh <- j
		}
		close(jobCh)
		wg.Wait()
		close(entCh)
	}()

	entries := make([]localEntry, 0, len(jobs))
	for e := range entCh {
		entries = append(entries, e)
	}

	matches := map[int]mlHit{}
	for _, item := range req.Results {
		rTitle := normMatchText(item.Title)
		if rTitle == "" {
			continue
		}
		rArtist := normMatchText(item.Artist)
		var rArtistTokens []string
		if rArtist != "" && rArtist != "unknown artist" {
			for _, tok := range strings.Fields(rArtist) {
				if len(tok) >= 3 {
					rArtistTokens = append(rArtistTokens, tok)
				}
			}
		}

		for _, e := range entries {
			titleMatch := (e.normTitle == rTitle) || (e.tagTitle == rTitle) ||
				(len(rTitle) >= 4 && (strings.Contains(e.normTitle, rTitle) || strings.Contains(e.tagTitle, rTitle))) ||
				(len(e.normTitle) >= 4 && strings.Contains(rTitle, e.normTitle)) ||
				(len(e.tagTitle) >= 4 && strings.Contains(rTitle, e.tagTitle))
			if !titleMatch {
				continue
			}

			artistMatch := len(rArtistTokens) == 0
			if !artistMatch {
				for _, tok := range rArtistTokens {
					if strings.Contains(e.normArtist, tok) || strings.Contains(e.tagArtist, tok) || strings.Contains(e.normFullFN, tok) {
						artistMatch = true
						break
					}
				}
			}
			if artistMatch {
				matches[item.Index] = mlHit{
					ExistingPath:   e.filePath,
					ExistingSource: e.sourceLabel,
				}
				break
			}
		}
	}

	out := mlResp{
		Success:      true,
		MatchedCount: len(matches),
		Matches:      matches,
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(out)
}
