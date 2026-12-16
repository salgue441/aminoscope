// Package results serves the published evaluation results.
package results

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
)

// Errors returned by Read.
var (
	ErrNotFound = errors.New("results file not found")
	ErrInvalid  = errors.New("results file is not a JSON object")
)

// Store reads a results JSON file on every call, so edits show up without a restart.
type Store struct{ path string }

// NewStore creates a Store for path.
func NewStore(path string) *Store { return &Store{path: path} }

// Read returns the raw JSON object.
func (s *Store) Read() ([]byte, error) {
	raw, err := os.ReadFile(s.path)
	if errors.Is(err, os.ErrNotExist) {
		return nil, fmt.Errorf("%w: %s", ErrNotFound, s.path)
	}
	if err != nil {
		return nil, err
	}
	var probe map[string]json.RawMessage
	if err := json.Unmarshal(raw, &probe); err != nil {
		return nil, fmt.Errorf("%w: %v", ErrInvalid, err)
	}
	return raw, nil
}
