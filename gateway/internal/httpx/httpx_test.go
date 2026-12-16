package httpx

import (
	"bytes"
	"context"
	"encoding/json"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

var ok = http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(http.StatusOK) })

func do(h http.Handler, req *http.Request) *httptest.ResponseRecorder {
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	return rec
}

func TestWriteErrorUsesTheEnvelope(t *testing.T) {
	rec := httptest.NewRecorder()
	WriteError(rec, http.StatusNotFound, "not_found", "no such protein")
	var body struct {
		Error struct{ Code, Message string }
	}
	_ = json.Unmarshal(rec.Body.Bytes(), &body)
	if rec.Code != 404 || body.Error.Code != "not_found" || body.Error.Message != "no such protein" {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
	if rec.Header().Get("Content-Type") != "application/json; charset=utf-8" {
		t.Fatalf("content type %q", rec.Header().Get("Content-Type"))
	}
}

func TestWriteJSONEncodesValueAndStatus(t *testing.T) {
	rec := httptest.NewRecorder()
	WriteJSON(rec, http.StatusCreated, map[string]int{"a": 1})
	if rec.Code != 201 || strings.TrimSpace(rec.Body.String()) != `{"a":1}` {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
}

func TestWriteJSONReportsUnencodableValues(t *testing.T) {
	rec := httptest.NewRecorder()
	WriteJSON(rec, 200, make(chan int))
	if rec.Code != 500 {
		t.Fatalf("got %d", rec.Code)
	}
}

func TestRequestIDIsGeneratedAndEchoed(t *testing.T) {
	var seen string
	h := RequestID(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { seen = IDFrom(r.Context()) }))
	rec := do(h, httptest.NewRequest("GET", "/", nil))
	if seen == "" || rec.Header().Get("X-Request-ID") != seen {
		t.Fatalf("id %q header %q", seen, rec.Header().Get("X-Request-ID"))
	}
}

func TestRequestIDKeepsSafeIncomingAndReplacesUnsafe(t *testing.T) {
	h := RequestID(ok)
	req := httptest.NewRequest("GET", "/", nil)
	req.Header.Set("X-Request-ID", "abc-123_OK")
	if got := do(h, req).Header().Get("X-Request-ID"); got != "abc-123_OK" {
		t.Fatalf("got %q", got)
	}
	for _, bad := range []string{"has space", "new\nline", strings.Repeat("a", 100)} {
		req := httptest.NewRequest("GET", "/", nil)
		req.Header.Set("X-Request-ID", bad)
		if got := do(h, req).Header().Get("X-Request-ID"); got == bad || got == "" {
			t.Errorf("unsafe id %q was kept as %q", bad, got)
		}
	}
}

func TestIDFromEmptyContext(t *testing.T) {
	if IDFrom(context.Background()) != "" {
		t.Fatal("expected empty id")
	}
}

func TestRecoverTurnsPanicsInto500(t *testing.T) {
	var logs bytes.Buffer
	h := Recover(slog.New(slog.NewTextHandler(&logs, nil)))(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { panic("boom") }))
	rec := do(h, httptest.NewRequest("GET", "/", nil))
	if rec.Code != 500 || !strings.Contains(rec.Body.String(), "internal") || !strings.Contains(logs.String(), "boom") {
		t.Fatalf("%d %s | %s", rec.Code, rec.Body, logs.String())
	}
}

func TestLoggingRecordsMethodPathStatusAndDuration(t *testing.T) {
	var logs bytes.Buffer
	h := Logging(slog.New(slog.NewTextHandler(&logs, nil)))(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusTeapot)
	}))
	do(h, httptest.NewRequest("GET", "/brew", nil))
	for _, want := range []string{"method=GET", "path=/brew", "status=418", "duration="} {
		if !strings.Contains(logs.String(), want) {
			t.Errorf("log missing %q: %s", want, logs.String())
		}
	}
}

func TestLoggingDefaultsStatusTo200(t *testing.T) {
	var logs bytes.Buffer
	h := Logging(slog.New(slog.NewTextHandler(&logs, nil)))(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte("x"))
	}))
	do(h, httptest.NewRequest("GET", "/", nil))
	if !strings.Contains(logs.String(), "status=200") {
		t.Fatal(logs.String())
	}
}

func TestCORSAllowsListedOriginsOnly(t *testing.T) {
	h := CORS([]string{"https://app.example"})(ok)
	req := httptest.NewRequest("GET", "/", nil)
	req.Header.Set("Origin", "https://app.example")
	rec := do(h, req)
	if rec.Header().Get("Access-Control-Allow-Origin") != "https://app.example" || rec.Header().Get("Vary") != "Origin" {
		t.Fatalf("headers %v", rec.Header())
	}
	req = httptest.NewRequest("GET", "/", nil)
	req.Header.Set("Origin", "https://evil.example")
	if do(h, req).Header().Get("Access-Control-Allow-Origin") != "" {
		t.Fatal("disallowed origin got CORS headers")
	}
}

func TestCORSPreflightIsAnsweredWithoutReachingTheHandler(t *testing.T) {
	called := false
	h := CORS([]string{"*"})(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { called = true }))
	req := httptest.NewRequest("OPTIONS", "/api/v1/x", nil)
	req.Header.Set("Origin", "https://any.example")
	req.Header.Set("Access-Control-Request-Method", "GET")
	rec := do(h, req)
	if rec.Code != 204 || called || rec.Header().Get("Access-Control-Allow-Methods") == "" {
		t.Fatalf("%d called=%v %v", rec.Code, called, rec.Header())
	}
	if rec.Header().Get("Access-Control-Allow-Origin") != "https://any.example" {
		t.Fatalf("wildcard should echo the origin: %v", rec.Header())
	}
}

func TestRateLimitRejectsBurstOverflowWithRetryAfter(t *testing.T) {
	now := time.Unix(0, 0)
	h := RateLimit(1, 2, func() time.Time { return now })(ok)
	get := func(ip string) *httptest.ResponseRecorder {
		req := httptest.NewRequest("GET", "/", nil)
		req.RemoteAddr = ip + ":1234"
		return do(h, req)
	}
	for i := 0; i < 2; i++ {
		if get("1.1.1.1").Code != 200 {
			t.Fatalf("request %d of the burst should pass", i+1)
		}
	}
	rec := get("1.1.1.1")
	if rec.Code != 429 || rec.Header().Get("Retry-After") == "" {
		t.Fatalf("%d %v", rec.Code, rec.Header())
	}
	if get("2.2.2.2").Code != 200 {
		t.Fatal("other clients are independent")
	}
	now = now.Add(1100 * time.Millisecond)
	if get("1.1.1.1").Code != 200 {
		t.Fatal("token should have refilled")
	}
}

func TestRateLimitForgetsIdleClients(t *testing.T) {
	now := time.Unix(0, 0)
	limiter := newLimiter(10, 1, func() time.Time { return now })
	for i := 0; i < 5; i++ {
		limiter.allow(string(rune('a' + i)))
	}
	now = now.Add(time.Hour)
	limiter.allow("fresh")
	if limiter.size() != 1 {
		t.Fatalf("idle entries not evicted: %d", limiter.size())
	}
}

func TestRateLimitHandlesAddressWithoutPort(t *testing.T) {
	h := RateLimit(1, 1, time.Now)(ok)
	req := httptest.NewRequest("GET", "/", nil)
	req.RemoteAddr = "weird"
	if do(h, req).Code != 200 {
		t.Fatal("should not fail on odd RemoteAddr")
	}
}

func TestTimeoutSetsRequestDeadline(t *testing.T) {
	var deadline time.Time
	var has bool
	h := Timeout(time.Second)(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { deadline, has = r.Context().Deadline() }))
	do(h, httptest.NewRequest("GET", "/", nil))
	if !has || time.Until(deadline) > time.Second {
		t.Fatalf("deadline %v %v", deadline, has)
	}
}

func TestSecurityHeaders(t *testing.T) {
	rec := do(SecurityHeaders(ok), httptest.NewRequest("GET", "/", nil))
	if rec.Header().Get("X-Content-Type-Options") != "nosniff" || rec.Header().Get("Referrer-Policy") == "" {
		t.Fatalf("%v", rec.Header())
	}
}

func TestChainAppliesMiddlewareOutsideIn(t *testing.T) {
	var order []string
	mk := func(name string) Middleware {
		return func(next http.Handler) http.Handler {
			return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				order = append(order, name)
				next.ServeHTTP(w, r)
			})
		}
	}
	do(Chain(ok, mk("outer"), mk("inner")), httptest.NewRequest("GET", "/", nil))
	if strings.Join(order, ",") != "outer,inner" {
		t.Fatalf("%v", order)
	}
}
