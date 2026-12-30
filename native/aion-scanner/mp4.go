package main

import (
	"encoding/binary"
	"fmt"
	"io"
	"os"
	"sort"
	"strings"
)

func readMP4(filePath string, checkLinks bool) (TrackTags, float64, []string) {
	var tags TrackTags
	var duration float64
	var linkFields []string

	f, err := os.Open(filePath)
	if err != nil {
		return tags, 0, linkFields
	}
	defer f.Close()

	st, err := f.Stat()
	if err != nil {
		return tags, 0, linkFields
	}
	linkSet := map[string]bool{}
	walkMP4Atoms(f, 0, st.Size(), &tags, &duration, checkLinks, linkSet)

	for k := range linkSet {
		linkFields = append(linkFields, k)
	}
	sort.Strings(linkFields)
	return tags, duration, linkFields
}

func walkMP4Atoms(f *os.File, start, end int64, tags *TrackTags, duration *float64, checkLinks bool, linkSet map[string]bool) {
	pos := start
	hdr := make([]byte, 8)
	for pos+8 <= end {
		if _, err := f.Seek(pos, io.SeekStart); err != nil {
			break
		}
		if _, err := io.ReadFull(f, hdr); err != nil {
			break
		}
		size := int64(binary.BigEndian.Uint32(hdr[0:4]))
		atomType := string(hdr[4:8])
		hdrLen := int64(8)
		if size == 1 && pos+16 <= end {
			ext := make([]byte, 8)
			if _, err := io.ReadFull(f, ext); err != nil {
				break
			}
			size = int64(binary.BigEndian.Uint64(ext))
			hdrLen = 16
		} else if size == 0 {
			size = end - pos
		}
		if size < hdrLen || pos+size > end {
			break
		}

		bodyStart := pos + hdrLen
		bodyEnd := pos + size

		switch atomType {
		case "moov", "udta", "ilst":
			walkMP4Atoms(f, bodyStart, bodyEnd, tags, duration, checkLinks, linkSet)
		case "meta":
			// FullBox: skip 4 bytes version/flags
			if bodyStart+4 <= bodyEnd {
				walkMP4Atoms(f, bodyStart+4, bodyEnd, tags, duration, checkLinks, linkSet)
			}
		case "mvhd":
			if bodyEnd-bodyStart >= 24 {
				buf := make([]byte, 32)
				n, _ := f.Read(buf)
				if n >= 20 {
					ver := buf[0]
					if ver == 0 && n >= 20 {
						ts := binary.BigEndian.Uint32(buf[12:16])
						dur := binary.BigEndian.Uint32(buf[16:20])
						if ts > 0 {
							*duration = float64(dur) / float64(ts)
						}
					} else if ver == 1 && n >= 32 {
						ts := binary.BigEndian.Uint32(buf[20:24])
						dur := binary.BigEndian.Uint64(buf[24:32])
						if ts > 0 {
							*duration = float64(dur) / float64(ts)
						}
					}
				}
			}
		case "covr":
			tags.HasCover = true
		case "\xa9nam", "\xa9ART", "\xa9alb", "aART", "\xa9day", "\xa9gen", "\xa9lyr", "\xa9cmt", "trkn", "disk":
			data := readMP4DataSubAtom(f, bodyStart, bodyEnd)
			if len(data) == 0 {
				break
			}
			if atomType == "trkn" || atomType == "disk" {
				if len(data) >= 6 {
					num := binary.BigEndian.Uint16(data[2:4])
					tot := binary.BigEndian.Uint16(data[4:6])
					val := ""
					if num > 0 && tot > 0 {
						val = fmt.Sprintf("%d/%d", num, tot)
					} else if num > 0 {
						val = fmt.Sprintf("%d", num)
					}
					if atomType == "trkn" {
						tags.TrackNumber = val
					} else {
						tags.DiscNumber = val
					}
				}
			} else {
				txt := strings.TrimSpace(string(data))
				if checkLinks && containsLinksOrDomains(txt) {
					linkSet[atomType] = true
				}
				switch atomType {
				case "\xa9nam":
					tags.Title = txt
				case "\xa9ART":
					tags.Artist = txt
				case "\xa9alb":
					tags.Album = txt
				case "aART":
					tags.AlbumArtist = txt
				case "\xa9day":
					tags.Year = txt
				case "\xa9gen":
					tags.Genre = txt
				case "\xa9lyr":
					tags.Lyrics = txt
				}
			}
		}

		pos += size
	}
}

func readMP4DataSubAtom(f *os.File, start, end int64) []byte {
	pos := start
	hdr := make([]byte, 8)
	for pos+8 <= end {
		if _, err := f.Seek(pos, io.SeekStart); err != nil {
			return nil
		}
		if _, err := io.ReadFull(f, hdr); err != nil {
			return nil
		}
		size := int64(binary.BigEndian.Uint32(hdr[0:4]))
		t := string(hdr[4:8])
		if size < 8 || pos+size > end {
			return nil
		}
		if t == "data" && size > 16 && size <= 512*1024 {
			if _, err := f.Seek(pos+16, io.SeekStart); err != nil {
				return nil
			}
			out := make([]byte, size-16)
			if _, err := io.ReadFull(f, out); err == nil {
				return out
			}
			return nil
		}
		pos += size
	}
	return nil
}
