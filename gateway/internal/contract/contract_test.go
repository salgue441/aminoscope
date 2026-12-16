package contract

import (
	"encoding/json"
	"testing"

	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

func TestCheckpointsKeepNullsAndNeverReturnNilSlice(t *testing.T) {
	if got := Checkpoints(nil); got == nil || len(got) != 0 {
		t.Fatalf("got %#v", got)
	}
	v := 1.5
	raw, _ := json.Marshal(Checkpoints([]upstream.Checkpoint{{Step: 2, ValLoss: &v}}))
	if string(raw) != `[{"step":2,"valLoss":1.5,"valPerplexity":null}]` {
		t.Fatalf("%s", raw)
	}
}

func TestSummaries(t *testing.T) {
	got := Summaries([]protein.Summary{{Name: "A", Title: "T", Length: 3}})
	if len(got) != 1 || got[0].Length != 3 {
		t.Fatalf("%+v", got)
	}
	if Summaries(nil) == nil {
		t.Fatal("must not be nil")
	}
}

func TestProteinFromNormalizesAndRounds(t *testing.T) {
	ex := protein.Example{Name: "P", Structure: protein.Structure{
		Sequence: "MK", Coords: [][3]float64{{0, 0, 0}, {2, 0, 0}}, ResidueNumbers: []int{1, 2},
	}}
	p := ProteinFrom(ex)
	if p.Coords[0] != [3]float64{-1, 0, 0} || p.Coords[1] != [3]float64{1, 0, 0} {
		t.Fatalf("%v", p.Coords)
	}
}

func TestProfileFromRoundsToFourDecimals(t *testing.T) {
	p := ProfileFrom(3, upstream.Profile{Sensitivity: []float64{0.123456}, Normalized: nil})
	if p.Step != 3 || p.Sensitivity[0] != 0.1235 || p.Normalized == nil {
		t.Fatalf("%+v", p)
	}
}
