package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"io"
	"os"
	"sort"
	"strings"
	"unicode/utf16"
)

func decodeID3Text(enc byte, data []byte) string {
	if len(data) == 0 {
		return ""
	}
	switch enc {
	case 0: // ISO-8859-1
		data = bytes.TrimRight(data, "\x00")
		runes := make([]rune, len(data))
		for i, b := range data {
			runes[i] = rune(b)
		}
		return strings.TrimSpace(string(runes))
	case 1: // UTF-16 with BOM
		return strings.TrimSpace(decodeUTF16(data, true))
	case 2: // UTF-16BE without BOM
		return strings.TrimSpace(decodeUTF16(data, false))
	case 3: // UTF-8
		data = bytes.TrimRight(data, "\x00")
		return strings.TrimSpace(string(data))
	default:
		data = bytes.TrimRight(data, "\x00")
		return strings.TrimSpace(string(data))
	}
}

func decodeUTF16(data []byte, hasBOM bool) string {
	if len(data) < 2 {
		return ""
	}
	bigEndian := true
	start := 0
	if hasBOM && len(data) >= 2 {
		if data[0] == 0xFF && data[1] == 0xFE {
			bigEndian = false
			start = 2
		} else if data[0] == 0xFE && data[1] == 0xFF {
			bigEndian = true
			start = 2
		}
	}
	u16 := make([]uint16, 0, (len(data)-start)/2)
	for i := start; i+1 < len(data); i += 2 {
		var v uint16
		if bigEndian {
			v = binary.BigEndian.Uint16(data[i : i+2])
		} else {
			v = binary.LittleEndian.Uint16(data[i : i+2])
		}
		if v == 0 {
			break
		}
		u16 = append(u16, v)
	}
	return string(utf16.Decode(u16))
}

func skipNullTerminated(enc byte, data []byte) []byte {
	if enc == 1 || enc == 2 {
		for i := 0; i+1 < len(data); i += 2 {
			if data[i] == 0 && data[i+1] == 0 {
				return data[i+2:]
			}
		}
		return nil
	}
	idx := bytes.IndexByte(data, 0)
	if idx < 0 {
		return nil
	}
	return data[idx+1:]
}

func parseSYLT(data []byte) string {
	if len(data) < 7 {
		return ""
	}
	enc := data[0]
	// skip lang(3) + timestamp format(1) + content type(1)
	rest := skipNullTerminated(enc, data[6:])
	if len(rest) == 0 {
		return ""
	}
	type pt struct {
		ms   uint32
		text string
	}
	var pts []pt
	for len(rest) > 4 {
		var textBytes []byte
		if enc == 1 || enc == 2 {
			found := -1
			for i := 0; i+1 < len(rest); i += 2 {
				if rest[i] == 0 && rest[i+1] == 0 {
					found = i
					break
				}
			}
			if found < 0 || found+6 > len(rest) {
				break
			}
			textBytes = rest[:found]
			ms := binary.BigEndian.Uint32(rest[found+2 : found+6])
			pts = append(pts, pt{ms: ms, text: decodeID3Text(enc, textBytes)})
			rest = rest[found+6:]
		} else {
			found := bytes.IndexByte(rest, 0)
			if found < 0 || found+5 > len(rest) {
				break
			}
			textBytes = rest[:found]
			ms := binary.BigEndian.Uint32(rest[found+1 : found+5])
			pts = append(pts, pt{ms: ms, text: decodeID3Text(enc, textBytes)})
			rest = rest[found+5:]
		}
	}
	if len(pts) == 0 {
		return ""
	}
	sort.Slice(pts, func(i, j int) bool { return pts[i].ms < pts[j].ms })
	var sb strings.Builder
	for i, p := range pts {
		m := p.ms / 60000
		rem := p.ms % 60000
		s := rem / 1000
		cs := (rem % 1000) / 10
		if i > 0 {
			sb.WriteByte('\n')
		}
		sb.WriteString(fmt.Sprintf("[%02d:%02d.%02d]%s", m, s, cs, p.text))
	}
	return sb.String()
}

func parseUSLT(data []byte) string {
	if len(data) < 5 {
		return ""
	}
	enc := data[0]
	rest := skipNullTerminated(enc, data[4:])
	if len(rest) == 0 {
		return ""
	}
	return decodeID3Text(enc, rest)
}

func unsynchsafe(b []byte) int {
	return (int(b[0]&0x7F) << 21) | (int(b[1]&0x7F) << 14) | (int(b[2]&0x7F) << 7) | int(b[3]&0x7F)
}

var mpeg1L3Bitrates = [16]int{0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0}
var mpeg2L3Bitrates = [16]int{0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0}
var mpeg1SampleRates = [4]int{44100, 48000, 32000, 0}
var mpeg2SampleRates = [4]int{22050, 24000, 16000, 0}
var mpeg25SampleRates = [4]int{11025, 12000, 8000, 0}

func estimateMP3Duration(f *os.File, audioStart int64, fileSize int64) float64 {
	if audioStart >= fileSize {
		return 0
	}
	if _, err := f.Seek(audioStart, io.SeekStart); err != nil {
		return 0
	}
	buf := make([]byte, 16384)
	n, _ := f.Read(buf)
	buf = buf[:n]

	for i := 0; i+4 < len(buf); i++ {
		if buf[i] != 0xFF || (buf[i+1]&0xE0) != 0xE0 {
			continue
		}
		versionID := (buf[i+1] >> 3) & 0x03
		layer := (buf[i+1] >> 1) & 0x03
		brIdx := (buf[i+2] >> 4) & 0x0F
		srIdx := (buf[i+2] >> 2) & 0x03
		if versionID == 1 || layer == 0 || brIdx == 0 || brIdx == 15 || srIdx == 3 {
			continue
		}
		var bitrate, sampleRate, samplesPerFrame int
		switch versionID {
		case 3: // MPEG1
			bitrate = mpeg1L3Bitrates[brIdx]
			sampleRate = mpeg1SampleRates[srIdx]
			samplesPerFrame = 1152
		case 2: // MPEG2
			bitrate = mpeg2L3Bitrates[brIdx]
			sampleRate = mpeg2SampleRates[srIdx]
			samplesPerFrame = 576
		case 0: // MPEG2.5
			bitrate = mpeg2L3Bitrates[brIdx]
			sampleRate = mpeg25SampleRates[srIdx]
			samplesPerFrame = 576
		}
		if bitrate <= 0 || sampleRate <= 0 {
			continue
		}

		// Check Xing / Info header for exact VBR frame count
		channelMode := (buf[i+3] >> 6) & 0x03
		var xingOff int
		if versionID == 3 {
			if channelMode == 3 {
				xingOff = i + 4 + 17
			} else {
				xingOff = i + 4 + 32
			}
		} else {
			if channelMode == 3 {
				xingOff = i + 4 + 9
			} else {
				xingOff = i + 4 + 17
			}
		}
		if xingOff+12 <= len(buf) {
			tag := string(buf[xingOff : xingOff+4])
			if tag == "Xing" || tag == "Info" {
				flags := binary.BigEndian.Uint32(buf[xingOff+4 : xingOff+8])
				if flags&0x01 != 0 {
					frames := binary.BigEndian.Uint32(buf[xingOff+8 : xingOff+12])
					if frames > 0 {
						return float64(frames) * float64(samplesPerFrame) / float64(sampleRate)
					}
				}
			}
		}

		audioBytes := fileSize - (audioStart + int64(i))
		if audioBytes <= 0 {
			return 0
		}
		return float64(audioBytes*8) / float64(bitrate*1000)
	}
	return 0
}

func readMP3(filePath string, fileSize int64, checkLinks bool) (TrackTags, float64, []string) {
	var tags TrackTags
	var linkFields []string
	f, err := os.Open(filePath)
	if err != nil {
		return tags, 0, linkFields
	}
	defer f.Close()

	hdr := make([]byte, 10)
	if _, err := io.ReadFull(f, hdr); err != nil {
		return tags, 0, linkFields
	}

	var audioStart int64 = 0
	if string(hdr[:3]) == "ID3" {
		major := hdr[3]
		flags := hdr[5]
		tagSize := int64(unsynchsafe(hdr[6:10]))
		audioStart = 10 + tagSize
		if flags&0x10 != 0 {
			audioStart += 10
		}

		// Skip extended header if present
		pos := int64(10)
		if flags&0x40 != 0 {
			extHdr := make([]byte, 4)
			if _, err := io.ReadFull(f, extHdr); err == nil {
				var extSize int64
				if major == 4 {
					extSize = int64(unsynchsafe(extHdr))
				} else {
					extSize = int64(binary.BigEndian.Uint32(extHdr)) + 4
				}
				pos += extSize
				_, _ = f.Seek(pos, io.SeekStart)
			}
		}

		linkSet := map[string]bool{}
		endPos := 10 + tagSize
		frameHdr := make([]byte, 10)

		for pos+10 <= endPos {
			if _, err := f.Seek(pos, io.SeekStart); err != nil {
				break
			}
			if _, err := io.ReadFull(f, frameHdr); err != nil {
				break
			}
			if frameHdr[0] == 0 {
				break // padding
			}
			frameID := string(frameHdr[:4])
			var frameSize int64
			if major == 4 {
				frameSize = int64(unsynchsafe(frameHdr[4:8]))
			} else {
				frameSize = int64(binary.BigEndian.Uint32(frameHdr[4:8]))
			}
			if frameSize <= 0 || pos+10+frameSize > endPos+16 {
				break
			}
			pos += 10

			// Skip reading huge APIC binary image payloads — just mark has_cover!
			if frameID == "APIC" {
				tags.HasCover = true
				pos += frameSize
				continue
			}

			// Cap individual text/lyric frame read to 512 KB for safety
			if frameSize > 512*1024 {
				pos += frameSize
				continue
			}

			payload := make([]byte, frameSize)
			if _, err := io.ReadFull(f, payload); err != nil {
				break
			}
			pos += frameSize

			if len(payload) == 0 {
				continue
			}

			if strings.HasPrefix(frameID, "W") && checkLinks {
				linkSet[frameID] = true
				continue
			}

			switch frameID {
			case "TIT2":
				tags.Title = decodeID3Text(payload[0], payload[1:])
				if checkLinks && containsLinksOrDomains(tags.Title) {
					linkSet["title"] = true
				}
			case "TPE1":
				tags.Artist = decodeID3Text(payload[0], payload[1:])
				if checkLinks && containsLinksOrDomains(tags.Artist) {
					linkSet["artist"] = true
				}
			case "TALB":
				tags.Album = decodeID3Text(payload[0], payload[1:])
				if checkLinks && containsLinksOrDomains(tags.Album) {
					linkSet["album"] = true
				}
			case "TPE2":
				tags.AlbumArtist = decodeID3Text(payload[0], payload[1:])
				if checkLinks && containsLinksOrDomains(tags.AlbumArtist) {
					linkSet["album_artist"] = true
				}
			case "TDRC", "TYER":
				if tags.Year == "" {
					tags.Year = decodeID3Text(payload[0], payload[1:])
				}
			case "TRCK":
				tags.TrackNumber = decodeID3Text(payload[0], payload[1:])
			case "TPOS":
				tags.DiscNumber = decodeID3Text(payload[0], payload[1:])
			case "TCON":
				tags.Genre = decodeID3Text(payload[0], payload[1:])
				if checkLinks && containsLinksOrDomains(tags.Genre) {
					linkSet["genre"] = true
				}
			case "TBPM":
				tags.BPM = decodeID3Text(payload[0], payload[1:])
			case "TKEY":
				tags.Key = decodeID3Text(payload[0], payload[1:])
			case "USLT":
				if tags.Lyrics == "" {
					tags.Lyrics = parseUSLT(payload)
				}
				if checkLinks && containsLinksOrDomains(tags.Lyrics) {
					linkSet["lyrics"] = true
				}
			case "SYLT":
				if tags.SyncedLyrics == "" {
					tags.SyncedLyrics = parseSYLT(payload)
				}
			case "COMM", "TXXX", "TPUB", "TCOP", "TENC":
				if checkLinks {
					txt := decodeID3Text(payload[0], payload[1:])
					if containsLinksOrDomains(txt) {
						linkSet[frameID] = true
					}
				}
			}
		}

		for k := range linkSet {
			linkFields = append(linkFields, k)
		}
		sort.Strings(linkFields)
	}

	dur := estimateMP3Duration(f, audioStart, fileSize)
	return tags, dur, linkFields
}
