package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/results"
	"github.com/salgue441/aminoscope/gateway/internal/service"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

type fakeViewer struct {
	checkpoints    []upstream.Checkpoint
	checkpointsErr error
	profile        upstream.Profile
	profileErr     error
	readyErr       error
}

func (f *fakeViewer) Proteins() []protein.Summary {
	return []protein.Summary{{Name: "AAA", Title: "Alpha", Length: 2}}
}

func (f *fakeViewer) Protein(name string) (protein.Example, error) {
	if name != "AAA" {
		return protein.Example{}, fmt.Errorf("%w: %s", service.ErrProteinNotFound, name)
	}
	return protein.Example{Name: "AAA", Title: "Alpha", Structure: protein.Structure{
		Sequence: "MK", Coords: [][3]float64{{0.123456, 0, 0}, {1, -1, 0.5}}, ResidueNumbers: []int{1, 2},
	}}, nil
}

func (f *fakeViewer) Checkpoints(context.Context) ([]upstream.Checkpoint, error) {
	return f.checkpoints, f.checkpointsErr
}

func (f *fakeViewer) Profile(_ context.Context, name string, step int) (upstream.Profile, error) {
	return f.profile, f.profileErr
}

func (f *fakeViewer) Ready(context.Context) error { return f.readyErr }

type fakeResults struct {
	raw []byte
	err error
}

func (f fakeResults) Read() ([]byte, error) { return f.raw, f.err }

func newHandler(v *fakeViewer, r fakeResults) http.Handler {
	return New(v, r, Options{})
}

func get(h http.Handler, path string) *httptest.ResponseRecorder {
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("GET", path, nil))
	return rec
}

func errorCode(t *testing.T, rec *httptest.ResponseRecorder) string {
	t.Helper()
	var body struct{ Error struct{ Code string } }
	if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
		t.Fatalf("not an error envelope: %s", rec.Body)
	}
	return body.Error.Code
}

func TestHealthzAlwaysOK(t *testing.T) {
	rec := get(newHandler(&fakeViewer{readyErr: upstream.ErrUnavailable}, fakeResults{}), "/healthz")
	if rec.Code != 200 || !strings.Contains(rec.Body.String(), `"ok"`) {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
}

func TestReadyzReflectsModelService(t *testing.T) {
	h := newHandler(&fakeViewer{}, fakeResults{})
	if get(h, "/readyz").Code != 200 {
		t.Fatal("expected ready")
	}
	down := newHandler(&fakeViewer{readyErr: upstream.ErrUnavailable}, fakeResults{})
	rec := get(down, "/readyz")
	if rec.Code != 503 || errorCode(t, rec) != "model_unavailable" {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
}

func TestCheckpointsUseCamelCaseAndNulls(t *testing.T) {
	loss, ppl := 2.5, 12.2
	h := newHandler(&fakeViewer{checkpoints: []upstream.Checkpoint{{Step: 1}, {Step: 5, ValLoss: &loss, ValPerplexity: &ppl}}}, fakeResults{})
	rec := get(h, "/api/v1/checkpoints")
	want := `[{"step":1,"valLoss":null,"valPerplexity":null},{"step":5,"valLoss":2.5,"valPerplexity":12.2}]`
	if rec.Code != 200 || strings.TrimSpace(rec.Body.String()) != want {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
	if !strings.Contains(rec.Header().Get("Cache-Control"), "max-age") {
		t.Fatalf("cache header %q", rec.Header().Get("Cache-Control"))
	}
}

func TestCheckpointsWhenModelServiceIsDown(t *testing.T) {
	rec := get(newHandler(&fakeViewer{checkpointsErr: upstream.ErrUnavailable}, fakeResults{}), "/api/v1/checkpoints")
	if rec.Code != 503 || errorCode(t, rec) != "model_unavailable" {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
}

func TestCheckpointsEmptyListIsAnArrayNotNull(t *testing.T) {
	rec := get(newHandler(&fakeViewer{checkpoints: nil}, fakeResults{}), "/api/v1/checkpoints")
	if strings.TrimSpace(rec.Body.String()) != "[]" {
		t.Fatalf("got %s", rec.Body)
	}
}

func TestProteinList(t *testing.T) {
	rec := get(newHandler(&fakeViewer{}, fakeResults{}), "/api/v1/proteins")
	if strings.TrimSpace(rec.Body.String()) != `[{"name":"AAA","title":"Alpha","length":2}]` {
		t.Fatalf("%s", rec.Body)
	}
}

func TestProteinDetailReturnsUnitNormalizedRoundedCoordinates(t *testing.T) {
	rec := get(newHandler(&fakeViewer{}, fakeResults{}), "/api/v1/proteins/AAA")
	var body struct {
		Name, Title, Sequence string
		Coords                [][3]float64
		ResidueNumbers        []int
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
		t.Fatal(err)
	}
	if rec.Code != 200 || body.Sequence != "MK" || body.Coords[0] != [3]float64{-0.617, 0.7039, -0.3519} || body.ResidueNumbers[1] != 2 {
		t.Fatalf("%d %+v", rec.Code, body)
	}
	if !strings.Contains(rec.Header().Get("Cache-Control"), "86400") {
		t.Fatalf("cache %q", rec.Header().Get("Cache-Control"))
	}
}

func TestUnknownProteinIs404(t *testing.T) {
	rec := get(newHandler(&fakeViewer{}, fakeResults{}), "/api/v1/proteins/ZZZ")
	if rec.Code != 404 || errorCode(t, rec) != "protein_not_found" {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
}

func TestProfileSuccessIsRoundedAndImmutablyCacheable(t *testing.T) {
	v := &fakeViewer{profile: upstream.Profile{Sensitivity: []float64{1.234567, 2}, Normalized: []float64{0, 0.987654}}}
	rec := get(newHandler(v, fakeResults{}), "/api/v1/proteins/AAA/profile?step=5")
	if rec.Code != 200 {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
	var body struct {
		Step        int
		Sensitivity []float64
		Normalized  []float64
	}
	_ = json.Unmarshal(rec.Body.Bytes(), &body)
	if body.Step != 5 || body.Sensitivity[0] != 1.2346 || body.Normalized[1] != 0.9877 {
		t.Fatalf("%+v", body)
	}
	if !strings.Contains(rec.Header().Get("Cache-Control"), "immutable") {
		t.Fatalf("cache %q", rec.Header().Get("Cache-Control"))
	}
}

func TestProfileRejectsMissingOrNonNumericStep(t *testing.T) {
	h := newHandler(&fakeViewer{}, fakeResults{})
	for _, path := range []string{"/api/v1/proteins/AAA/profile", "/api/v1/proteins/AAA/profile?step=abc", "/api/v1/proteins/AAA/profile?step=-1"} {
		rec := get(h, path)
		if rec.Code != 400 || errorCode(t, rec) != "invalid_step" {
			t.Errorf("%s: %d %s", path, rec.Code, rec.Body)
		}
	}
}

func TestProfileErrorMapping(t *testing.T) {
	cases := []struct {
		err    error
		status int
		code   string
	}{
		{service.ErrProteinNotFound, 404, "protein_not_found"},
		{service.ErrStepNotFound, 404, "step_not_found"},
		{fmt.Errorf("%w: sequence too long", upstream.ErrInvalid), 400, "invalid_request"},
		{upstream.ErrUnavailable, 503, "model_unavailable"},
		{context.DeadlineExceeded, 504, "timeout"},
		{errors.New("surprise"), 500, "internal"},
	}
	for _, c := range cases {
		rec := get(newHandler(&fakeViewer{profileErr: c.err}, fakeResults{}), "/api/v1/proteins/AAA/profile?step=1")
		if rec.Code != c.status || errorCode(t, rec) != c.code {
			t.Errorf("%v: got %d %s", c.err, rec.Code, rec.Body)
		}
	}
}

func TestResultsPassThroughAndErrors(t *testing.T) {
	rec := get(newHandler(&fakeViewer{}, fakeResults{raw: []byte(`{"models":[]}`)}), "/api/v1/results")
	if rec.Code != 200 || rec.Body.String() != `{"models":[]}` || rec.Header().Get("Content-Type") != "application/json; charset=utf-8" {
		t.Fatalf("%d %s %v", rec.Code, rec.Body, rec.Header())
	}
	missing := get(newHandler(&fakeViewer{}, fakeResults{err: results.ErrNotFound}), "/api/v1/results")
	if missing.Code != 404 || errorCode(t, missing) != "results_not_found" {
		t.Fatalf("%d %s", missing.Code, missing.Body)
	}
	broken := get(newHandler(&fakeViewer{}, fakeResults{err: results.ErrInvalid}), "/api/v1/results")
	if broken.Code != 500 || errorCode(t, broken) != "internal" {
		t.Fatalf("%d %s", broken.Code, broken.Body)
	}
}

func TestUnknownRouteIsAnEnvelope404(t *testing.T) {
	rec := get(newHandler(&fakeViewer{}, fakeResults{}), "/nope")
	if rec.Code != 404 || errorCode(t, rec) != "not_found" {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
}

func TestMiddlewareStackIsApplied(t *testing.T) {
	h := New(&fakeViewer{}, fakeResults{}, Options{CORSOrigins: []string{"https://ui.example"}, RateRPS: 1, RateBurst: 1, Timeout: time.Second})
	req := httptest.NewRequest("GET", "/healthz", nil)
	req.Header.Set("Origin", "https://ui.example")
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Header().Get("X-Request-ID") == "" || rec.Header().Get("Access-Control-Allow-Origin") != "https://ui.example" || rec.Header().Get("X-Content-Type-Options") != "nosniff" {
		t.Fatalf("missing middleware headers: %v", rec.Header())
	}
	second := httptest.NewRecorder()
	h.ServeHTTP(second, httptest.NewRequest("GET", "/healthz", nil))
	if second.Code != 429 {
		t.Fatalf("rate limit not applied: %d", second.Code)
	}
}
