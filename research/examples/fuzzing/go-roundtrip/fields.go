// Package fields joins string fields into one line and splits them back.
//
// Contract: Split(Join(fs)) == fs for every non-empty fs. A comma inside a field
// is written as `\,` so it is not taken for a separator.
package fields

import "strings"

// Join escapes each field and joins the fields with commas.
func Join(fs []string) string {
	out := make([]string, len(fs))
	for i, f := range fs {
		out[i] = strings.ReplaceAll(f, ",", `\,`)
	}
	return strings.Join(out, ",")
}

// Split reverses Join.
func Split(s string) []string {
	var fs []string
	var cur strings.Builder
	for i := 0; i < len(s); i++ {
		switch {
		case s[i] == '\\' && i+1 < len(s):
			i++
			cur.WriteByte(s[i])
		case s[i] == ',':
			fs = append(fs, cur.String())
			cur.Reset()
		default:
			cur.WriteByte(s[i])
		}
	}
	return append(fs, cur.String())
}
