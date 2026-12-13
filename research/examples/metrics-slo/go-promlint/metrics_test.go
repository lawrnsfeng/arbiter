package checkout

import (
	"testing"

	"github.com/prometheus/client_golang/prometheus/testutil"
)

func TestMetricNamesLint(t *testing.T) {
	problems, err := testutil.GatherAndLint(NewRegistry())
	if err != nil {
		t.Fatal(err)
	}
	for _, p := range problems {
		t.Errorf("%s: %s", p.Metric, p.Text)
	}
}
