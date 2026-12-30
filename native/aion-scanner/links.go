package main

import (
	"regexp"
	"strings"
)

var (
	urlPattern     = regexp.MustCompile(`(?i)(https?://\S+|www\.\S+|t\.me/\S+|telegram\.me/\S+|instagram\.com/\S+|@[a-z0-9_]{3,})`)
	domainPattern  = regexp.MustCompile(`(?i)\b[a-z0-9][a-z0-9\-]{1,}\.(?:com|ir|net|org|me|tv|co|fm|io|cc|music|info|biz|vip|xyz)\b`)
	emailPattern   = regexp.MustCompile(`(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b`)
)

func containsLinksOrDomains(text string) bool {
	s := strings.TrimSpace(text)
	if s == "" {
		return false
	}
	return urlPattern.MatchString(s) || domainPattern.MatchString(s) || emailPattern.MatchString(s)
}
