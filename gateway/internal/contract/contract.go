// Package contract defines the JSON shapes of the public API, shared by the HTTP handlers and
// the offline export so the two can never drift apart.
package contract

import (
	"math"

	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

// Checkpoint is one saved model state.
type Checkpoint struct {
	Step          int      `json:"step"`
	ValLoss       *float64 `json:"valLoss"`
	ValPerplexity *float64 `json:"valPerplexity"`
}

// ProteinSummary is the list-view description of an example protein.
type ProteinSummary struct {
	Name   string `json:"name"`
	Title  string `json:"title"`
	Length int    `json:"length"`
}

// Protein is a unit-normalised C-alpha trace.
type Protein struct {
	Name           string       `json:"name"`
	Title          string       `json:"title"`
	Sequence       string       `json:"sequence"`
	Coords         [][3]float64 `json:"coords"`
	ResidueNumbers []int        `json:"residueNumbers"`
}

// Profile is a per-residue sensitivity profile at one checkpoint step.
type Profile struct {
	Step        int       `json:"step"`
	Sensitivity []float64 `json:"sensitivity"`
	Normalized  []float64 `json:"normalized"`
}

// Checkpoints converts upstream checkpoints; the result is never nil.
func Checkpoints(list []upstream.Checkpoint) []Checkpoint {
	out := make([]Checkpoint, 0, len(list))
	for _, c := range list {
		out = append(out, Checkpoint{c.Step, c.ValLoss, c.ValPerplexity})
	}
	return out
}

// Summaries converts catalog summaries; the result is never nil.
func Summaries(list []protein.Summary) []ProteinSummary {
	out := make([]ProteinSummary, 0, len(list))
	for _, s := range list {
		out = append(out, ProteinSummary{s.Name, s.Title, s.Length})
	}
	return out
}

// ProteinFrom normalises a structure to the unit sphere and rounds coordinates to 4 decimals.
func ProteinFrom(ex protein.Example) Protein {
	unit := ex.Structure.Normalized()
	coords := make([][3]float64, len(unit.Coords))
	for i, c := range unit.Coords {
		coords[i] = [3]float64{round4(c[0]), round4(c[1]), round4(c[2])}
	}
	return Protein{ex.Name, ex.Title, ex.Structure.Sequence, coords, ex.Structure.ResidueNumbers}
}

// ProfileFrom rounds an upstream profile to 4 decimals.
func ProfileFrom(step int, p upstream.Profile) Profile {
	return Profile{step, roundAll(p.Sensitivity), roundAll(p.Normalized)}
}

func round4(v float64) float64 { return math.Round(v*1e4) / 1e4 }

func roundAll(values []float64) []float64 {
	out := make([]float64, len(values))
	for i, v := range values {
		out[i] = round4(v)
	}
	return out
}
