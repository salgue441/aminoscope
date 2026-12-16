// Package export bakes every protein at every checkpoint into one JSON file, so the web app
// can run as a static showcase with no backend.
package export

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"strconv"

	"github.com/salgue441/aminoscope/gateway/internal/contract"
	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

// Source is the subset of the application layer the export needs.
type Source interface {
	Proteins() []protein.Summary
	Protein(name string) (protein.Example, error)
	Checkpoints(ctx context.Context) ([]upstream.Checkpoint, error)
	Profile(ctx context.Context, name string, step int) (upstream.Profile, error)
}

type demoProtein struct {
	contract.Protein
	Profiles map[string][]float64 `json:"profiles"`
}

type demoData struct {
	Checkpoints []contract.Checkpoint `json:"checkpoints"`
	Proteins    []demoProtein         `json:"proteins"`
}

// Demo writes the static-showcase document. Proteins the model's context window cannot hold
// are skipped; any other failure aborts the export.
func Demo(ctx context.Context, src Source, w io.Writer) error {
	checkpoints, err := src.Checkpoints(ctx)
	if err != nil {
		return err
	}
	out := demoData{Checkpoints: contract.Checkpoints(checkpoints), Proteins: []demoProtein{}}
	for _, summary := range src.Proteins() {
		ex, err := src.Protein(summary.Name)
		if err != nil {
			return err
		}
		profiles, err := profilesFor(ctx, src, summary.Name, checkpoints)
		if errors.Is(err, upstream.ErrInvalid) {
			continue
		}
		if err != nil {
			return err
		}
		out.Proteins = append(out.Proteins, demoProtein{contract.ProteinFrom(ex), profiles})
	}
	return json.NewEncoder(w).Encode(out)
}

func profilesFor(ctx context.Context, src Source, name string, checkpoints []upstream.Checkpoint) (map[string][]float64, error) {
	profiles := make(map[string][]float64, len(checkpoints))
	for _, c := range checkpoints {
		p, err := src.Profile(ctx, name, c.Step)
		if err != nil {
			return nil, err
		}
		profiles[strconv.Itoa(c.Step)] = contract.ProfileFrom(c.Step, p).Normalized
	}
	return profiles, nil
}
