package export

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"testing"

	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

type fakeSource struct {
	tooLong map[string]bool
	fail    error
}

func structure(n int) protein.Structure {
	s := protein.Structure{Sequence: "M"}
	for i := 0; i < n; i++ {
		s.Coords = append(s.Coords, [3]float64{float64(i), 0, 0})
		s.ResidueNumbers = append(s.ResidueNumbers, i+1)
	}
	return s
}

func (f fakeSource) Proteins() []protein.Summary {
	return []protein.Summary{{Name: "short", Length: 2}, {Name: "long", Length: 9}}
}

func (f fakeSource) Protein(name string) (protein.Example, error) {
	return protein.Example{Name: name, Title: name, Structure: structure(2)}, nil
}

func (f fakeSource) Checkpoints(context.Context) ([]upstream.Checkpoint, error) {
	return []upstream.Checkpoint{{Step: 1}, {Step: 4}}, f.fail
}

func (f fakeSource) Profile(_ context.Context, name string, step int) (upstream.Profile, error) {
	if f.tooLong[name] {
		return upstream.Profile{}, fmt.Errorf("%w: too long", upstream.ErrInvalid)
	}
	return upstream.Profile{Normalized: []float64{float64(step), 0.5}}, nil
}

func TestDemoBakesEveryProteinAtEveryCheckpoint(t *testing.T) {
	var buf bytes.Buffer
	if err := Demo(context.Background(), fakeSource{}, &buf); err != nil {
		t.Fatal(err)
	}
	var out struct {
		Checkpoints []struct{ Step int }
		Proteins    []struct {
			Name     string
			Sequence string
			Coords   [][3]float64
			Profiles map[string][]float64
		}
	}
	if err := json.Unmarshal(buf.Bytes(), &out); err != nil {
		t.Fatal(err)
	}
	if len(out.Checkpoints) != 2 || len(out.Proteins) != 2 {
		t.Fatalf("%s", buf.String())
	}
	if p := out.Proteins[0]; p.Name != "short" || len(p.Coords) != 2 || p.Profiles["4"][0] != 4 || len(p.Profiles) != 2 {
		t.Fatalf("%+v", p)
	}
}

func TestDemoSkipsProteinsTheModelContextCannotHold(t *testing.T) {
	var buf bytes.Buffer
	if err := Demo(context.Background(), fakeSource{tooLong: map[string]bool{"long": true}}, &buf); err != nil {
		t.Fatal(err)
	}
	var out struct{ Proteins []struct{ Name string } }
	_ = json.Unmarshal(buf.Bytes(), &out)
	if len(out.Proteins) != 1 || out.Proteins[0].Name != "short" {
		t.Fatalf("%s", buf.String())
	}
}

func TestDemoFailsWhenTheModelServiceIsDown(t *testing.T) {
	err := Demo(context.Background(), fakeSource{fail: upstream.ErrUnavailable}, &bytes.Buffer{})
	if !errors.Is(err, upstream.ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
}

type brokenWriter struct{}

func (brokenWriter) Write([]byte) (int, error) { return 0, errors.New("disk full") }

func TestDemoReportsWriteErrors(t *testing.T) {
	if err := Demo(context.Background(), fakeSource{}, brokenWriter{}); err == nil {
		t.Fatal("expected write error")
	}
}

type brokenCatalog struct{ fakeSource }

func (brokenCatalog) Protein(string) (protein.Example, error) {
	return protein.Example{}, errors.New("corrupt catalog")
}

func TestDemoFailsOnUnreadableProtein(t *testing.T) {
	if err := Demo(context.Background(), brokenCatalog{}, &bytes.Buffer{}); err == nil {
		t.Fatal("expected error")
	}
}

type failingProfile struct{ fakeSource }

func (failingProfile) Profile(context.Context, string, int) (upstream.Profile, error) {
	return upstream.Profile{}, upstream.ErrUnavailable
}

func TestDemoAbortsOnProfileFailure(t *testing.T) {
	if err := Demo(context.Background(), failingProfile{}, &bytes.Buffer{}); !errors.Is(err, upstream.ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
}
