package results

import (
	"errors"
	"os"
	"path/filepath"
	"testing"
)

func write(t *testing.T, content string) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), "results.json")
	if err := os.WriteFile(path, []byte(content), 0o600); err != nil {
		t.Fatal(err)
	}
	return path
}

func TestReadReturnsRawJSONObject(t *testing.T) {
	raw, err := NewStore(write(t, `{"models":[1,2]}`)).Read()
	if err != nil || string(raw) != `{"models":[1,2]}` {
		t.Fatalf("got %q, %v", raw, err)
	}
}

func TestReadPicksUpEditsWithoutRestart(t *testing.T) {
	path := write(t, `{"v":1}`)
	store := NewStore(path)
	_, _ = store.Read()
	if err := os.WriteFile(path, []byte(`{"v":2}`), 0o600); err != nil {
		t.Fatal(err)
	}
	if raw, _ := store.Read(); string(raw) != `{"v":2}` {
		t.Fatalf("stale read: %s", raw)
	}
}

func TestMissingFileIsErrNotFound(t *testing.T) {
	if _, err := NewStore(filepath.Join(t.TempDir(), "nope.json")).Read(); !errors.Is(err, ErrNotFound) {
		t.Fatalf("got %v", err)
	}
}

func TestInvalidJSONIsRejected(t *testing.T) {
	for _, content := range []string{`not json`, `[1,2]`, ``} {
		if _, err := NewStore(write(t, content)).Read(); !errors.Is(err, ErrInvalid) {
			t.Errorf("%q: got %v", content, err)
		}
	}
}

func TestUnreadablePathReportsOriginalError(t *testing.T) {
	_, err := NewStore(t.TempDir()).Read() // a directory, not a file
	if err == nil || errors.Is(err, ErrNotFound) {
		t.Fatalf("got %v", err)
	}
}
