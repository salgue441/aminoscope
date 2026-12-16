// Package api implements the gateway's public HTTP contract (see openapi.yaml).
package api

import (
	"context"
	"errors"
	"log/slog"
	"net/http"
	"strconv"
	"time"

	"github.com/salgue441/aminoscope/gateway/internal/contract"
	"github.com/salgue441/aminoscope/gateway/internal/httpx"
	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/results"
	"github.com/salgue441/aminoscope/gateway/internal/service"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

// Viewer is what the handlers need from the application layer.
type Viewer interface {
	Proteins() []protein.Summary
	Protein(name string) (protein.Example, error)
	Checkpoints(ctx context.Context) ([]upstream.Checkpoint, error)
	Profile(ctx context.Context, name string, step int) (upstream.Profile, error)
	Ready(ctx context.Context) error
}

// ResultsReader supplies the evaluation results document.
type ResultsReader interface{ Read() ([]byte, error) }

// Options configure the middleware stack. Zero values disable the matching middleware.
type Options struct {
	CORSOrigins []string
	RateRPS     float64
	RateBurst   int
	Timeout     time.Duration
	Logger      *slog.Logger
}

type handlers struct {
	viewer  Viewer
	results ResultsReader
}

// New builds the full HTTP handler: routes plus middleware.
func New(viewer Viewer, res ResultsReader, opts Options) http.Handler {
	h := &handlers{viewer: viewer, results: res}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", h.healthz)
	mux.HandleFunc("GET /readyz", h.readyz)
	mux.HandleFunc("GET /api/v1/checkpoints", h.checkpoints)
	mux.HandleFunc("GET /api/v1/proteins", h.proteins)
	mux.HandleFunc("GET /api/v1/proteins/{name}", h.protein)
	mux.HandleFunc("GET /api/v1/proteins/{name}/profile", h.profile)
	mux.HandleFunc("GET /api/v1/results", h.resultsDoc)
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		httpx.WriteError(w, http.StatusNotFound, "not_found", "no such route")
	})

	log := opts.Logger
	if log == nil {
		log = slog.New(slog.DiscardHandler)
	}
	stack := []httpx.Middleware{httpx.RequestID, httpx.Recover(log), httpx.Logging(log), httpx.SecurityHeaders}
	if len(opts.CORSOrigins) > 0 {
		stack = append(stack, httpx.CORS(opts.CORSOrigins))
	}
	if opts.RateRPS > 0 {
		stack = append(stack, httpx.RateLimit(opts.RateRPS, max(opts.RateBurst, 1), time.Now))
	}
	if opts.Timeout > 0 {
		stack = append(stack, httpx.Timeout(opts.Timeout))
	}
	return httpx.Chain(mux, stack...)
}

func (h *handlers) healthz(w http.ResponseWriter, _ *http.Request) {
	httpx.WriteJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

func (h *handlers) readyz(w http.ResponseWriter, r *http.Request) {
	if err := h.viewer.Ready(r.Context()); err != nil {
		writeFailure(w, err)
		return
	}
	httpx.WriteJSON(w, http.StatusOK, map[string]string{"status": "ready"})
}

func (h *handlers) checkpoints(w http.ResponseWriter, r *http.Request) {
	list, err := h.viewer.Checkpoints(r.Context())
	if err != nil {
		writeFailure(w, err)
		return
	}
	w.Header().Set("Cache-Control", "public, max-age=15")
	httpx.WriteJSON(w, http.StatusOK, contract.Checkpoints(list))
}

func (h *handlers) proteins(w http.ResponseWriter, _ *http.Request) {
	w.Header().Set("Cache-Control", "public, max-age=86400")
	httpx.WriteJSON(w, http.StatusOK, contract.Summaries(h.viewer.Proteins()))
}

func (h *handlers) protein(w http.ResponseWriter, r *http.Request) {
	ex, err := h.viewer.Protein(r.PathValue("name"))
	if err != nil {
		writeFailure(w, err)
		return
	}
	w.Header().Set("Cache-Control", "public, max-age=86400")
	httpx.WriteJSON(w, http.StatusOK, contract.ProteinFrom(ex))
}

func (h *handlers) profile(w http.ResponseWriter, r *http.Request) {
	step, err := strconv.Atoi(r.URL.Query().Get("step"))
	if err != nil || step < 0 {
		httpx.WriteError(w, http.StatusBadRequest, "invalid_step", "query parameter step must be a non-negative integer")
		return
	}
	p, err := h.viewer.Profile(r.Context(), r.PathValue("name"), step)
	if err != nil {
		writeFailure(w, err)
		return
	}
	w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
	httpx.WriteJSON(w, http.StatusOK, contract.ProfileFrom(step, p))
}

func (h *handlers) resultsDoc(w http.ResponseWriter, _ *http.Request) {
	raw, err := h.results.Read()
	if err != nil {
		writeFailure(w, err)
		return
	}
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "public, max-age=60")
	_, _ = w.Write(raw)
}

// writeFailure maps domain errors onto HTTP statuses and error codes.
func writeFailure(w http.ResponseWriter, err error) {
	switch {
	case errors.Is(err, service.ErrProteinNotFound):
		httpx.WriteError(w, http.StatusNotFound, "protein_not_found", err.Error())
	case errors.Is(err, service.ErrStepNotFound):
		httpx.WriteError(w, http.StatusNotFound, "step_not_found", err.Error())
	case errors.Is(err, results.ErrNotFound):
		httpx.WriteError(w, http.StatusNotFound, "results_not_found", "no results have been published yet")
	case errors.Is(err, upstream.ErrInvalid):
		httpx.WriteError(w, http.StatusBadRequest, "invalid_request", err.Error())
	case errors.Is(err, context.DeadlineExceeded):
		httpx.WriteError(w, http.StatusGatewayTimeout, "timeout", "the request took too long")
	case errors.Is(err, upstream.ErrUnavailable):
		httpx.WriteError(w, http.StatusServiceUnavailable, "model_unavailable", "the model service is not available; try again shortly")
	default:
		httpx.WriteError(w, http.StatusInternalServerError, "internal", "internal server error")
	}
}
