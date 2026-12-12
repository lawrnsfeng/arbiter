package checkout

import "github.com/prometheus/client_golang/prometheus"

// NewRegistry registers the checkout metrics. The names break Prometheus naming rules on purpose:
// latency in milliseconds instead of the base unit, and a counter without the _total suffix.
func NewRegistry() *prometheus.Registry {
	reg := prometheus.NewRegistry()
	reg.MustRegister(
		prometheus.NewHistogram(prometheus.HistogramOpts{Name: "checkout_latency_milliseconds", Help: "Checkout latency."}),
		prometheus.NewCounter(prometheus.CounterOpts{Name: "checkout_orders", Help: "Orders placed."}),
	)
	return reg
}
