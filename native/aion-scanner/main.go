package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"math"
	"os"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
	"sync"
)

type TrackTags struct {
	Title        string `json:"title"`
	Artist       string `json:"artist"`
	Album        string `json:"album"`
	AlbumArtist  string `json:"album_artist"`
	Year         string `json:"year"`
	TrackNumber  string `json:"track_number"`
	DiscNumber   string `json:"disc_number"`
	Genre        string `json:"genre"`
	BPM          string `json:"bpm,omitempty"`
	Key          string `json:"key,omitempty"`
	HasCover     bool   `json:"has_cover"`
	Lyrics       string `json:"lyrics"`
	SyncedLyrics string `json:"synced_lyrics"`
}

type ScannedTrack struct {
	FilePath    string    `json:"file_path"`
	FileName    string    `json:"file_name"`
	FileSizeMB  float64   `json:"file_size_mb"`
	Mtime       float64   `json:"mtime"`
	Duration    float64   `json:"duration"`
	Format      string    `json:"format"`
	SourceDir   string    `json:"source_dir,omitempty"`
	FolderPath  string    `json:"folder_path,omitempty"`
	FolderLabel string    `json:"folder_label,omitempty"`
	HasLinks    bool      `json:"has_links"`
	LinkFields  []string  `json:"link_fields"`
	Tags        TrackTags `json:"tags"`
}

type ScanOutput struct {
	Success     bool           `json:"success"`
	Count       int            `json:"count"`
	Directories []string       `json:"directories"`
	Tracks      []ScannedTrack `json:"tracks"`
}

type fileJob struct {
	path      string
	sourceDir string
}

var supportedExts = map[string]bool{
	".mp3":  true,
	".flac": true,
	".m4a":  true,
	".mp4":  true,
	".wav":  true,
	".ogg":  true,
}

func scanOne(job fileJob, checkLinks bool, mode string) (ScannedTrack, bool) {
	info, err := os.Stat(job.path)
	if err != nil || info.IsDir() {
		return ScannedTrack{}, false
	}
	ext := strings.ToLower(filepath.Ext(job.path))
	fname := filepath.Base(job.path)
	stem := strings.TrimSuffix(fname, filepath.Ext(fname))

	var tags TrackTags
	var dur float64
	var linkFields []string

	switch ext {
	case ".mp3":
		tags, dur, linkFields = readMP3(job.path, info.Size(), checkLinks)
	case ".flac":
		tags, dur, linkFields = readFLAC(job.path, checkLinks)
	case ".m4a", ".mp4":
		tags, dur, linkFields = readMP4(job.path, checkLinks)
	default:
		// WAV/OGG: basic fallback
		tags = TrackTags{}
	}

	if checkLinks && containsLinksOrDomains(stem) {
		found := false
		for _, lf := range linkFields {
			if lf == "filename" {
				found = true
				break
			}
		}
		if !found {
			linkFields = append(linkFields, "filename")
		}
	}
	if linkFields == nil {
		linkFields = []string{}
	}

	if mode == "player" {
		if tags.Title == "" {
			tags.Title = stem
		}
		if tags.Artist == "" {
			tags.Artist = "Unknown Artist"
		}
		if tags.Album == "" {
			tags.Album = "Unknown Album"
		}
		if tags.Genre == "" {
			tags.Genre = "Unknown Genre"
		}
		if len(tags.Year) > 4 {
			tags.Year = tags.Year[:4]
		}
	}

	folderPath := filepath.Dir(job.path)
	folderLabel := filepath.Base(job.sourceDir)
	if rel, err := filepath.Rel(job.sourceDir, folderPath); err == nil && rel != "." && rel != "" {
		folderLabel = folderLabel + " / " + filepath.ToSlash(rel)
	}

	return ScannedTrack{
		FilePath:    job.path,
		FileName:    fname,
		FileSizeMB:  math.Round((float64(info.Size())/(1024*1024))*100) / 100,
		Mtime:       float64(info.ModTime().UnixNano()) / 1e9,
		Duration:    math.Round(dur*100) / 100,
		Format:      strings.ToUpper(strings.TrimPrefix(ext, ".")),
		SourceDir:   job.sourceDir,
		FolderPath:  folderPath,
		FolderLabel: folderLabel,
		HasLinks:    len(linkFields) > 0,
		LinkFields:  linkFields,
		Tags:        tags,
	}, true
}

func runScan(args []string) {
	fs := flag.NewFlagSet("scan", flag.ExitOnError)
	mode := fs.String("mode", "player", "scan mode: player or organizer")
	checkLinks := fs.Bool("check-links", false, "detect embedded URLs/domains in tags and filenames")
	_ = fs.Parse(args)
	dirs := fs.Args()

	var validDirs []string
	seenDir := map[string]bool{}
	seenFile := map[string]bool{}
	var jobs []fileJob

	for _, raw := range dirs {
		clean := strings.TrimSpace(raw)
		if clean == "" {
			continue
		}
		absDir, err := filepath.Abs(clean)
		if err != nil {
			continue
		}
		st, err := os.Stat(absDir)
		if err != nil || !st.IsDir() {
			continue
		}
		dirKey := strings.ToLower(absDir)
		if seenDir[dirKey] {
			continue
		}
		seenDir[dirKey] = true
		validDirs = append(validDirs, absDir)

		_ = filepath.WalkDir(absDir, func(p string, d os.DirEntry, err error) error {
			if err != nil || d.IsDir() {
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
			fKey := strings.ToLower(absFile)
			if seenFile[fKey] {
				return nil
			}
			seenFile[fKey] = true
			jobs = append(jobs, fileJob{path: absFile, sourceDir: absDir})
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

	jobCh := make(chan fileJob, 256)
	resCh := make(chan ScannedTrack, 256)
	var wg sync.WaitGroup

	for i := 0; i < numWorkers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := range jobCh {
				if tr, ok := scanOne(j, *checkLinks, *mode); ok {
					resCh <- tr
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
		close(resCh)
	}()

	tracks := make([]ScannedTrack, 0, len(jobs))
	for tr := range resCh {
		tracks = append(tracks, tr)
	}

	if *mode == "player" {
		sort.Slice(tracks, func(i, j int) bool {
			ai, aj := strings.ToLower(tracks[i].Tags.Artist), strings.ToLower(tracks[j].Tags.Artist)
			if ai != aj {
				return ai < aj
			}
			bi, bj := strings.ToLower(tracks[i].Tags.Album), strings.ToLower(tracks[j].Tags.Album)
			if bi != bj {
				return bi < bj
			}
			return strings.ToLower(tracks[i].Tags.Title) < strings.ToLower(tracks[j].Tags.Title)
		})
	} else {
		sort.Slice(tracks, func(i, j int) bool {
			return strings.ToLower(tracks[i].FilePath) < strings.ToLower(tracks[j].FilePath)
		})
	}

	out := ScanOutput{
		Success:     true,
		Count:       len(tracks),
		Directories: validDirs,
		Tracks:      tracks,
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(out)
}

func runHash(args []string) {
	// Concurrent SHA-256 hashing for fast duplicate detection
	type hashRes struct {
		Path string `json:"path"`
		Hash string `json:"hash"`
	}
	numWorkers := runtime.NumCPU() * 2
	if numWorkers < 4 {
		numWorkers = 4
	}
	inCh := make(chan string, 128)
	outCh := make(chan hashRes, 128)
	var wg sync.WaitGroup
	for i := 0; i < numWorkers; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for p := range inCh {
				f, err := os.Open(p)
				if err != nil {
					continue
				}
				h := sha256.New()
				_, err = io.Copy(h, f)
				_ = f.Close()
				if err == nil {
					outCh <- hashRes{Path: p, Hash: hex.EncodeToString(h.Sum(nil))}
				}
			}
		}()
	}
	go func() {
		for _, p := range args {
			inCh <- p
		}
		close(inCh)
		wg.Wait()
		close(outCh)
	}()
	results := map[string]string{}
	for r := range outCh {
		results[r.Path] = r.Hash
	}
	_ = json.NewEncoder(os.Stdout).Encode(results)
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "Usage: aion-scanner <scan|hash|duplicates|match-library> [args...]")
		os.Exit(1)
	}
	switch os.Args[1] {
	case "scan":
		runScan(os.Args[2:])
	case "hash":
		runHash(os.Args[2:])
	case "duplicates":
		runDuplicatesStdin()
	case "match-library":
		runMatchLibraryStdin()
	default:
		fmt.Fprintf(os.Stderr, "Unknown subcommand: %s\n", os.Args[1])
		os.Exit(1)
	}
}
