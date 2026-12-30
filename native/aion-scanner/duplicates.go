package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"os"
	"path/filepath"
	"regexp"
	"runtime"
	"sort"
	"strings"
	"sync"
)

var (
	dupCopySuffixRe = regexp.MustCompile(`(?i)(?:\s*[\(\[]\s*(?:copy|\d+)\s*[\)\]]|\s*-\s*copy(?:\s*\(\d+\))?|\s+copy(?:\s+\d+)?)$`)
	dupNonWordRe    = regexp.MustCompile(`[^\p{L}\p{N}]+`)
	dupSpacesRe     = regexp.MustCompile(`\s+`)
)

func normalizeDupText(s string) string {
	s = strings.ToLower(strings.TrimSpace(s))
	s = strings.ReplaceAll(s, "ي", "ی")
	s = strings.ReplaceAll(s, "ك", "ک")
	s = strings.ReplaceAll(s, "\u200c", " ")
	s = dupNonWordRe.ReplaceAllString(s, " ")
	return strings.TrimSpace(dupSpacesRe.ReplaceAllString(s, " "))
}

type dupReq struct {
	FilePaths []string `json:"file_paths"`
}

type dupFileMeta struct {
	FilePath      string  `json:"file_path"`
	FileName      string  `json:"file_name"`
	Format        string  `json:"format"`
	FileSizeBytes int64   `json:"-"`
	FileSizeMB    float64 `json:"file_size_mb"`
	Title         string  `json:"title"`
	Artist        string  `json:"artist"`
	NormStem      string  `json:"-"`
	HasCopySuffix bool    `json:"-"`
	Recommended   bool    `json:"recommended_keep"`
}

type dupGroup struct {
	Reason string        `json:"reason"`
	Label  string        `json:"label"`
	Files  []dupFileMeta `json:"files"`
}

type dupResp struct {
	Success            bool       `json:"success"`
	DuplicateGroups    []dupGroup `json:"duplicate_groups"`
	DuplicateFileCount int        `json:"duplicate_file_count"`
	TotalScanned       int        `json:"total_scanned"`
}

func sha256File(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

func runDuplicatesStdin() {
	var req dupReq
	if err := json.NewDecoder(os.Stdin).Decode(&req); err != nil {
		fmt.Fprintf(os.Stderr, "invalid json: %v\n", err)
		os.Exit(1)
	}

	// Deduplicate input paths
	seenAbs := map[string]bool{}
	uniquePaths := make([]string, 0, len(req.FilePaths))
	for _, raw := range req.FilePaths {
		abs, err := filepath.Abs(strings.TrimSpace(raw))
		if err != nil {
			continue
		}
		k := strings.ToLower(abs)
		if seenAbs[k] {
			continue
		}
		seenAbs[k] = true
		uniquePaths = append(uniquePaths, abs)
	}

	numWorkers := runtime.NumCPU() * 2
	if numWorkers < 4 {
		numWorkers = 4
	}
	if numWorkers > 32 {
		numWorkers = 32
	}

	// Parallel stat + tag reading
	pathCh := make(chan string, 256)
	metaCh := make(chan dupFileMeta, 256)
	var wg sync.WaitGroup
	for i := 0; i < numWorkers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for p := range pathCh {
				info, err := os.Stat(p)
				if err != nil || info.IsDir() {
					continue
				}
				ext := strings.ToLower(filepath.Ext(p))
				fname := filepath.Base(p)
				stem := strings.TrimSuffix(fname, filepath.Ext(fname))
				hasCopy := dupCopySuffixRe.MatchString(stem)
				cleanStem := strings.TrimSpace(dupCopySuffixRe.ReplaceAllString(stem, ""))

				var tags TrackTags
				switch ext {
				case ".mp3":
					tags, _, _ = readMP3(p, info.Size(), false)
				case ".flac":
					tags, _, _ = readFLAC(p, false)
				case ".m4a", ".mp4":
					tags, _, _ = readMP4(p, false)
				}

				metaCh <- dupFileMeta{
					FilePath:      p,
					FileName:      fname,
					Format:        strings.ToUpper(strings.TrimPrefix(ext, ".")),
					FileSizeBytes: info.Size(),
					FileSizeMB:    math.Round((float64(info.Size())/(1024*1024))*100) / 100,
					Title:         strings.TrimSpace(tags.Title),
					Artist:        strings.TrimSpace(tags.Artist),
					NormStem:      normalizeDupText(cleanStem),
					HasCopySuffix: hasCopy,
				}
			}
		}()
	}

	go func() {
		for _, p := range uniquePaths {
			pathCh <- p
		}
		close(pathCh)
		wg.Wait()
		close(metaCh)
	}()

	items := make([]dupFileMeta, 0, len(uniquePaths))
	for m := range metaCh {
		items = append(items, m)
	}
	sort.Slice(items, func(i, j int) bool {
		return strings.ToLower(items[i].FilePath) < strings.ToLower(items[j].FilePath)
	})

	grouped := map[string]bool{}
	var groups []dupGroup

	addGroup := func(reason, label string, members []dupFileMeta) {
		if len(members) < 2 {
			return
		}
		// Pick best copy to keep
		bestIdx := 0
		scoreOf := func(m dupFileMeta) (int, int, int, int64) {
			lossless := 0
			if m.Format == "FLAC" || m.Format == "WAV" {
				lossless = 1
			}
			cleanName := 1
			if m.HasCopySuffix {
				cleanName = 0
			}
			hasTags := 0
			if m.Title != "" && m.Artist != "" {
				hasTags = 1
			}
			return lossless, cleanName, hasTags, m.FileSizeBytes
		}
		b0, b1, b2, b3 := scoreOf(members[0])
		for i := 1; i < len(members); i++ {
			c0, c1, c2, c3 := scoreOf(members[i])
			if c0 > b0 || (c0 == b0 && (c1 > b1 || (c1 == b1 && (c2 > b2 || (c2 == b2 && c3 > b3))))) {
				bestIdx = i
				b0, b1, b2, b3 = c0, c1, c2, c3
			}
		}
		outMembers := make([]dupFileMeta, len(members))
		for i, m := range members {
			grouped[m.FilePath] = true
			m.Recommended = (i == bestIdx)
			outMembers[i] = m
		}
		groups = append(groups, dupGroup{
			Reason: reason,
			Label:  label,
			Files:  outMembers,
		})
	}

	// Pass 1: Exact content SHA-256 hash (only hash files sharing identical byte size!)
	bySize := map[int64][]dupFileMeta{}
	for _, m := range items {
		bySize[m.FileSizeBytes] = append(bySize[m.FileSizeBytes], m)
	}
	var hashCandidates []dupFileMeta
	for _, list := range bySize {
		if len(list) >= 2 {
			hashCandidates = append(hashCandidates, list...)
		}
	}

	if len(hashCandidates) > 0 {
		type hOut struct {
			m    dupFileMeta
			hash string
		}
		hcCh := make(chan dupFileMeta, 128)
		hoCh := make(chan hOut, 128)
		var hwg sync.WaitGroup
		for i := 0; i < numWorkers; i++ {
			hwg.Add(1)
			go func() {
				defer hwg.Done()
				for m := range hcCh {
					if h, err := sha256File(m.FilePath); err == nil {
						hoCh <- hOut{m: m, hash: h}
					}
				}
			}()
		}
		go func() {
			for _, m := range hashCandidates {
				hcCh <- m
			}
			close(hcCh)
			hwg.Wait()
			close(hoCh)
		}()
		byHash := map[string][]dupFileMeta{}
		for res := range hoCh {
			byHash[res.hash] = append(byHash[res.hash], res.m)
		}
		for _, members := range byHash {
			if len(members) >= 2 {
				lbl := members[0].FileName
				if members[0].Artist != "" && members[0].Title != "" {
					lbl = members[0].Artist + " - " + members[0].Title
				}
				addGroup("exact_hash", lbl, members)
			}
		}
	}

	// Pass 2: Matching normalized Artist + Title
	byTag := map[string][]dupFileMeta{}
	for _, m := range items {
		if grouped[m.FilePath] {
			continue
		}
		na := normalizeDupText(m.Artist)
		nt := normalizeDupText(m.Title)
		if na != "" && nt != "" {
			key := na + "||" + nt
			byTag[key] = append(byTag[key], m)
		}
	}
	for _, members := range byTag {
		if len(members) >= 2 {
			addGroup("same_metadata", members[0].Artist+" - "+members[0].Title, members)
		}
	}

	// Pass 3: Matching normalized filename stem
	byStem := map[string][]dupFileMeta{}
	for _, m := range items {
		if grouped[m.FilePath] || len(m.NormStem) < 3 {
			continue
		}
		byStem[m.NormStem] = append(byStem[m.NormStem], m)
	}
	for _, members := range byStem {
		if len(members) >= 2 {
			addGroup("same_filename", members[0].FileName, members)
		}
	}

	dupCount := 0
	for _, g := range groups {
		dupCount += len(g.Files) - 1
	}
	if groups == nil {
		groups = []dupGroup{}
	}

	out := dupResp{
		Success:            true,
		DuplicateGroups:    groups,
		DuplicateFileCount: dupCount,
		TotalScanned:       len(items),
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(out)
}
