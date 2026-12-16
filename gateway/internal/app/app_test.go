package app

import (
	"bytes"
	"context"
	"encoding/json"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// fakeModel stands in for the Python service.
func fakeModel(t *testing.T) *httptest.Server {
	t.Helper()
	mux := http.NewServeMux()
	mux.HandleFunc("GET /internal/health", func(w http.ResponseWriter, r *http.Request) { _, _ = w.Write([]byte(`{"status":"ok"}`)) })
	mux.HandleFunc("GET /internal/checkpoints", func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(`[{"step":1,"val_loss":null,"val_perplexity":null},{"step":9,"val_loss":2.5,"val_perplexity":12.2}]`))
	})
	mux.HandleFunc("POST /internal/profile", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Sequence string `json:"sequence"`
		}
		_ = json.NewDecoder(r.Body).Decode(&body)
		if len(body.Sequence) > 100 { // like the real service with a short context window
			w.WriteHeader(400)
			_, _ = w.Write([]byte(`{"detail":"sequence too long"}`))
			return
		}
		n := len(body.Sequence)
		vals := make([]float64, n)
		for i := range vals {
			vals[i] = float64(i) / float64(n)
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"sensitivity": vals, "normalized": vals})
	})
	srv := httptest.NewServer(mux)
	t.Cleanup(srv.Close)
	return srv
}

func env(values map[string]string) func(string) string {
	return func(key string) string { return values[key] }
}

func TestExportWritesAStaticDemoDocument(t *testing.T) {
	model := fakeModel(t)
	out := filepath.Join(t.TempDir(), "demo.json")
	var stdout, stderr bytes.Buffer
	err := Run(context.Background(), []string{"export", "-out", out}, env(map[string]string{"MODEL_URL": model.URL}), &stdout, &stderr)
	if err != nil {
		t.Fatal(err)
	}
	raw, _ := os.ReadFile(out)
	var doc struct {
		Checkpoints []struct{ Step int }
		Proteins    []struct {
			Name     string
			Profiles map[string][]float64
		}
	}
	if err := json.Unmarshal(raw, &doc); err != nil {
		t.Fatal(err)
	}
	names := []string{}
	for _, p := range doc.Proteins {
		names = append(names, p.Name)
		if len(p.Profiles) != 2 {
			t.Errorf("%s has %d profiles", p.Name, len(p.Profiles))
		}
	}
	// 1BTL (263) and 1EMA (221) exceed the fake model's 100-residue limit and are skipped.
	if len(doc.Checkpoints) != 2 || strings.Join(names, ",") != "1PGA" {
		t.Fatalf("checkpoints=%d proteins=%v", len(doc.Checkpoints), names)
	}
}

func TestExportToStdoutByDefault(t *testing.T) {
	model := fakeModel(t)
	var stdout bytes.Buffer
	if err := Run(context.Background(), []string{"export"}, env(map[string]string{"MODEL_URL": model.URL}), &stdout, &bytes.Buffer{}); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(stdout.String(), `"checkpoints"`) {
		t.Fatalf("%.80s", stdout.String())
	}
}

func TestExportFailsClearlyWithoutTheModelService(t *testing.T) {
	err := Run(context.Background(), []string{"export"}, env(map[string]string{"MODEL_URL": "http://127.0.0.1:1"}), &bytes.Buffer{}, &bytes.Buffer{})
	if err == nil {
		t.Fatal("expected error")
	}
}

func TestExportRejectsUnwritableOutput(t *testing.T) {
	model := fakeModel(t)
	err := Run(context.Background(), []string{"export", "-out", "/nonexistent-dir/x.json"}, env(map[string]string{"MODEL_URL": model.URL}), &bytes.Buffer{}, &bytes.Buffer{})
	if err == nil {
		t.Fatal("expected error")
	}
}

func freeAddr(t *testing.T) string {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = ln.Close() }()
	return ln.Addr().String()
}

func TestServeBuildsTheStackAndStopsOnCancel(t *testing.T) {
	model := fakeModel(t)
	results := filepath.Join(t.TempDir(), "results.json")
	_ = os.WriteFile(results, []byte(`{"models":[]}`), 0o600)
	addr := freeAddr(t)
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan error, 1)
	go func() {
		done <- Run(ctx, []string{"serve"}, env(map[string]string{
			"GATEWAY_ADDR": addr, "MODEL_URL": model.URL, "RESULTS_PATH": results,
		}), &bytes.Buffer{}, &bytes.Buffer{})
	}()
	var resp *http.Response
	var err error
	for i := 0; i < 50; i++ {
		if resp, err = http.Get("http://" + addr + "/api/v1/proteins/1PGA/profile?step=9"); err == nil {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	if err != nil {
		t.Fatal(err)
	}
	var body struct{ Normalized []float64 }
	_ = json.NewDecoder(resp.Body).Decode(&body)
	_ = resp.Body.Close()
	if resp.StatusCode != 200 || len(body.Normalized) != 56 {
		t.Fatalf("status %d, %d residues", resp.StatusCode, len(body.Normalized))
	}
	if r, _ := http.Get("http://" + addr + "/api/v1/results"); r == nil || r.StatusCode != 200 {
		t.Fatal("results not served")
	}
	cancel()
	select {
	case err := <-done:
		if err != nil {
			t.Fatalf("shutdown error: %v", err)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("did not stop")
	}
}

func TestDefaultCommandIsServe(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	err := Run(ctx, nil, env(map[string]string{"GATEWAY_ADDR": freeAddr(t), "MODEL_URL": "http://127.0.0.1:1"}), &bytes.Buffer{}, &bytes.Buffer{})
	if err != nil {
		t.Fatalf("got %v", err)
	}
}

func TestServeFailsWhenPortIsTaken(t *testing.T) {
	ln, _ := net.Listen("tcp", "127.0.0.1:0")
	defer func() { _ = ln.Close() }()
	err := Run(context.Background(), []string{"serve"}, env(map[string]string{"GATEWAY_ADDR": ln.Addr().String(), "MODEL_URL": "http://127.0.0.1:1"}), &bytes.Buffer{}, &bytes.Buffer{})
	if err == nil {
		t.Fatal("expected listen error")
	}
}

func TestUnknownCommandAndBadConfig(t *testing.T) {
	if err := Run(context.Background(), []string{"launch"}, env(nil), &bytes.Buffer{}, &bytes.Buffer{}); err == nil || !strings.Contains(err.Error(), "unknown command") {
		t.Fatalf("got %v", err)
	}
	if err := Run(context.Background(), []string{"serve"}, env(map[string]string{"RATE_LIMIT_RPS": "x"}), &bytes.Buffer{}, &bytes.Buffer{}); err == nil {
		t.Fatal("expected config error")
	}
}

func TestExportRejectsUnknownFlags(t *testing.T) {
	err := Run(context.Background(), []string{"export", "-bogus"}, env(map[string]string{"MODEL_URL": "http://127.0.0.1:1"}), &bytes.Buffer{}, &bytes.Buffer{})
	if err == nil {
		t.Fatal("expected flag error")
	}
}
