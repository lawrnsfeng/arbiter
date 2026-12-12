// Package csvline writes one CSV record.
// Contract (RFC 4180): a field holding a comma, a quote or a newline is quoted, and each quote inside it is doubled.
package csvline

import "strings"

func Line(fields []string) string {
	out := make([]string, len(fields))
	for i, f := range fields {
		if strings.ContainsAny(f, ",\"\n") {
			f = `"` + strings.ReplaceAll(f, `"`, `""`) + `"`
		}
		out[i] = f
	}
	return strings.Join(out, ",") + "\n"
}
