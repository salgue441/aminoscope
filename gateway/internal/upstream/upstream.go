// Package upstream is the gateway's client for the Python model service.
package upstream

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"
)

// Errors the gateway maps onto its own HTTP statuses.
var (
	ErrNotFound    = errors.New("upstream: not found")
	ErrInvalid     = errors.New("upstream: invalid request")
	ErrUnavailable = errors.New("upstream: model service unavailable")
)

// Checkpoint describes one saved model state.
type Checkpoint struct {
	Step          int      `json:"step"`
	ValLoss       *float64 `json:"val_loss"`
	ValPerplexity *float64 `json:"val_perplexity"`
}

// Profile is the per-residue mutation sensitivity for one sequence at one checkpoint.
type Profile struct {
	Sensitivity []float64 `json:"sensitivity"`
	Normalized  []float64 `json:"normalized"`
}

// ModelClient is the port the gateway uses to reach the model service.
type ModelClient interface {
	Checkpoints(ctx context.Context) ([]Checkpoint, error)
	Profile(ctx context.Context, sequence string, step int) (Profile, error)
	Ping(ctx context.Context) error
}

// HTTPClient implements ModelClient over HTTP.
type HTTPClient struct {
	base string
	http *http.Client
}

// NewHTTPClient builds a client for the model service at base.
func NewHTTPClient(base string, timeout time.Duration) *HTTPClient {
	return &HTTPClient{base: strings.TrimRight(base, "/"), http: &http.Client{Timeout: timeout}}
}

// Checkpoints lists saved checkpoints with their validation metrics.
func (c *HTTPClient) Checkpoints(ctx context.Context) ([]Checkpoint, error) {
	var out []Checkpoint
	if err := c.do(ctx, http.MethodGet, "/internal/checkpoints", nil, &out); err != nil {
		return nil, err
	}
	return out, nil
}

// Profile asks the model service to score every substitution at every position.
func (c *HTTPClient) Profile(ctx context.Context, sequence string, step int) (Profile, error) {
	body, _ := json.Marshal(map[string]any{"sequence": sequence, "step": step})
	var out Profile
	if err := c.do(ctx, http.MethodPost, "/internal/profile", body, &out); err != nil {
		return Profile{}, err
	}
	return out, nil
}

// Ping checks that the model service is up.
func (c *HTTPClient) Ping(ctx context.Context) error {
	return c.do(ctx, http.MethodGet, "/internal/health", nil, nil)
}

func (c *HTTPClient) do(ctx context.Context, method, path string, body []byte, out any) error {
	req, err := http.NewRequestWithContext(ctx, method, c.base+path, bytes.NewReader(body))
	if err != nil {
		return fmt.Errorf("%w: %v", ErrUnavailable, err)
	}
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	resp, err := c.http.Do(req)
	if err != nil {
		return fmt.Errorf("%w: %v", ErrUnavailable, err)
	}
	defer func() { _ = resp.Body.Close() }()
	payload, err := io.ReadAll(io.LimitReader(resp.Body, 32<<20))
	if err != nil {
		return fmt.Errorf("%w: %v", ErrUnavailable, err)
	}
	if resp.StatusCode >= 400 {
		return statusError(resp.StatusCode, payload)
	}
	if out == nil {
		return nil
	}
	if err := json.Unmarshal(payload, out); err != nil {
		return fmt.Errorf("%w: malformed response: %v", ErrUnavailable, err)
	}
	return nil
}

func statusError(status int, payload []byte) error {
	var detail struct {
		Detail any `json:"detail"`
	}
	_ = json.Unmarshal(payload, &detail)
	message := ""
	if s, ok := detail.Detail.(string); ok {
		message = s
	}
	switch status {
	case http.StatusNotFound:
		return withDetail(ErrNotFound, message)
	case http.StatusBadRequest, http.StatusUnprocessableEntity:
		return withDetail(ErrInvalid, message)
	default:
		return withDetail(ErrUnavailable, fmt.Sprintf("status %d", status))
	}
}

func withDetail(base error, detail string) error {
	if detail == "" {
		return base
	}
	return fmt.Errorf("%w: %s", base, detail)
}
