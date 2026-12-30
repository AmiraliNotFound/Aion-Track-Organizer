package main

import (
	"encoding/binary"
	"io"
	"os"
	"sort"
	"strings"
)

func readFLAC(filePath string, checkLinks bool) (TrackTags, float64, []string) {
	var tags TrackTags
	var duration float64
	var linkFields []string

	f, err := os.Open(filePath)
	if err != nil {
		return tags, 0, linkFields
	}
	defer f.Close()

	magic := make([]byte, 4)
	if _, err := io.ReadFull(f, magic); err != nil || string(magic) != "fLaC" {
		return tags, 0, linkFields
	}

	linkSet := map[string]bool{}
	hdr := make([]byte, 4)

	for {
		if _, err := io.ReadFull(f, hdr); err != nil {
			break
		}
		isLast := (hdr[0] & 0x80) != 0
		blockType := hdr[0] & 0x7F
		blockLen := int64(hdr[1])<<16 | int64(hdr[2])<<8 | int64(hdr[3])

		switch blockType {
		case 0: // STREAMINFO
			if blockLen >= 18 {
				buf := make([]byte, 18)
				if _, err := io.ReadFull(f, buf); err == nil {
					sr := (uint32(buf[10]) << 12) | (uint32(buf[11]) << 4) | (uint32(buf[12]) >> 4)
					totalSamples := (uint64(buf[13]&0x0F) << 32) | uint64(binary.BigEndian.Uint32(buf[14:18]))
					if sr > 0 && totalSamples > 0 {
						duration = float64(totalSamples) / float64(sr)
					}
				}
				if blockLen > 18 {
					_, _ = f.Seek(blockLen-18, io.SeekCurrent)
				}
			} else {
				_, _ = f.Seek(blockLen, io.SeekCurrent)
			}
		case 4: // VORBIS_COMMENT
			if blockLen > 0 && blockLen <= 2*1024*1024 {
				buf := make([]byte, blockLen)
				if _, err := io.ReadFull(f, buf); err == nil {
					parseVorbisComments(buf, &tags, checkLinks, linkSet)
				}
			} else {
				_, _ = f.Seek(blockLen, io.SeekCurrent)
			}
		case 6: // PICTURE
			tags.HasCover = true
			_, _ = f.Seek(blockLen, io.SeekCurrent)
		default:
			_, _ = f.Seek(blockLen, io.SeekCurrent)
		}

		if isLast {
			break
		}
	}

	for k := range linkSet {
		linkFields = append(linkFields, k)
	}
	sort.Strings(linkFields)
	return tags, duration, linkFields
}

func parseVorbisComments(buf []byte, tags *TrackTags, checkLinks bool, linkSet map[string]bool) {
	if len(buf) < 8 {
		return
	}
	vendorLen := int(binary.LittleEndian.Uint32(buf[0:4]))
	pos := 4 + vendorLen
	if pos+4 > len(buf) {
		return
	}
	count := int(binary.LittleEndian.Uint32(buf[pos : pos+4]))
	pos += 4

	for i := 0; i < count && pos+4 <= len(buf); i++ {
		clen := int(binary.LittleEndian.Uint32(buf[pos : pos+4]))
		pos += 4
		if clen < 0 || pos+clen > len(buf) {
			break
		}
		entry := string(buf[pos : pos+clen])
		pos += clen
		eq := strings.IndexByte(entry, '=')
		if eq <= 0 {
			continue
		}
		k := strings.ToLower(strings.TrimSpace(entry[:eq]))
		v := strings.TrimSpace(entry[eq+1:])
		if checkLinks && containsLinksOrDomains(v) {
			linkSet[k] = true
		}
		switch k {
		case "title":
			tags.Title = v
		case "artist":
			tags.Artist = v
		case "album":
			tags.Album = v
		case "albumartist":
			tags.AlbumArtist = v
		case "date", "year":
			if tags.Year == "" {
				tags.Year = v
			}
		case "tracknumber":
			tags.TrackNumber = v
		case "discnumber":
			tags.DiscNumber = v
		case "genre":
			tags.Genre = v
		case "bpm":
			tags.BPM = v
		case "lyrics", "unsyncedlyrics":
			if tags.Lyrics == "" {
				tags.Lyrics = v
			}
		case "lyrics-lrc", "syncedlyrics":
			if tags.SyncedLyrics == "" {
				tags.SyncedLyrics = v
			}
		}
	}
}
