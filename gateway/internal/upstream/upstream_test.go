package upstream

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func newServer(t *testing.T, h http.HandlerFunc) *HTTPClient {
	t.Helper()
	srv := httptest.NewServer(h)
	t.Cleanup(srv.Close)
	return NewHTTPClient(srv.URL, 2*time.Second)
}

func TestCheckpointsMapsSnakeCaseAndNulls(t *testing.T) {
	c := newServer(t, func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/internal/checkpoints" {
			t.Errorf("path %s", r.URL.Path)
		}
		_, _ = w.Write([]byte(`[{"step":1,"val_loss":null,"val_perplexity":null},{"step":5,"val_loss":2.5,"val_perplexity":12.2}]`))
	})
	got, err := c.Checkpoints(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	if len(got) != 2 || got[0].ValLoss != nil || got[1].Step != 5 || *got[1].ValPerplexity != 12.2 {
		t.Fatalf("unexpected %+v", got)
	}
}

func TestProfilePostsSequenceAndStep(t *testing.T) {
	c := newServer(t, func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Sequence string `json:"sequence"`
			Step     int    `json:"step"`
		}
		_ = json.NewDecoder(r.Body).Decode(&body)
		if r.Method != http.MethodPost || body.Sequence != "MKV" || body.Step != 7 {
			t.Errorf("bad request %s %+v", r.Method, body)
		}
		_, _ = w.Write([]byte(`{"sensitivity":[1,2,3],"normalized":[0,0.5,1]}`))
	})
	p, err := c.Profile(context.Background(), "MKV", 7)
	if err != nil || len(p.Normalized) != 3 || p.Sensitivity[2] != 3 {
		t.Fatalf("got %+v, %v", p, err)
	}
}

func TestStatusCodesBecomeTypedErrors(t *testing.T) {
	cases := map[int]error{404: ErrNotFound, 400: ErrInvalid, 422: ErrInvalid, 500: ErrUnavailable, 503: ErrUnavailable}
	for status, want := range cases {
		c := newServer(t, func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(status)
			_, _ = w.Write([]byte(`{"detail":"nope"}`))
		})
		if _, err := c.Profile(context.Background(), "M", 1); !errors.Is(err, want) {
			t.Errorf("status %d: got %v, want %v", status, err, want)
		}
	}
}

func TestInvalidErrorCarriesUpstreamDetail(t *testing.T) {
	c := newServer(t, func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(400)
		_, _ = w.Write([]byte(`{"detail":"sequence too long"}`))
	})
	_, err := c.Profile(context.Background(), "M", 1)
	if err == nil || !errors.Is(err, ErrInvalid) || err.Error() == ErrInvalid.Error() {
		t.Fatalf("expected detail in error, got %v", err)
	}
}

func TestMalformedResponseIsUnavailable(t *testing.T) {
	c := newServer(t, func(w http.ResponseWriter, r *http.Request) { _, _ = w.Write([]byte("not json")) })
	if _, err := c.Checkpoints(context.Background()); !errors.Is(err, ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
}

func TestConnectionRefusedIsUnavailable(t *testing.T) {
	srv := httptest.NewServer(http.NotFoundHandler())
	url := srv.URL
	srv.Close()
	c := NewHTTPClient(url, time.Second)
	if _, err := c.Checkpoints(context.Background()); !errors.Is(err, ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
	if err := c.Ping(context.Background()); !errors.Is(err, ErrUnavailable) {
		t.Fatalf("ping got %v", err)
	}
}

func TestPingSucceedsOnHealthyService(t *testing.T) {
	c := newServer(t, func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/internal/health" {
			t.Errorf("path %s", r.URL.Path)
		}
		_, _ = w.Write([]byte(`{"status":"ok"}`))
	})
	if err := c.Ping(context.Background()); err != nil {
		t.Fatal(err)
	}
}

func TestCancelledContextIsUnavailable(t *testing.T) {
	c := newServer(t, func(w http.ResponseWriter, r *http.Request) { time.Sleep(200 * time.Millisecond) })
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err := c.Checkpoints(ctx); !errors.Is(err, ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
}

func TestBadBaseURLIsUnavailable(t *testing.T) {
	c := NewHTTPClient("http://bad host", time.Second)
	if err := c.Ping(context.Background()); !errors.Is(err, ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
}

func TestBareStatusErrorsHaveNoDetailSuffix(t *testing.T) {
	c := newServer(t, func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(404) })
	_, err := c.Profile(context.Background(), "M", 1)
	if !errors.Is(err, ErrNotFound) || err.Error() != ErrNotFound.Error() {
		t.Fatalf("got %v", err)
	}
}
