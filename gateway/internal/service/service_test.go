package service

import (
	"context"
	"errors"
	"sync"
	"sync/atomic"
	"testing"
	"testing/fstest"
	"time"

	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

type fakeModels struct {
	mu            sync.Mutex
	checkpoints   []upstream.Checkpoint
	checkpointErr error
	profileErr    error
	checkpointN   atomic.Int32
	profileN      atomic.Int32
	release       chan struct{}
	pingErr       error
}

func (f *fakeModels) Checkpoints(context.Context) ([]upstream.Checkpoint, error) {
	f.checkpointN.Add(1)
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.checkpoints, f.checkpointErr
}

func (f *fakeModels) Profile(_ context.Context, sequence string, step int) (upstream.Profile, error) {
	f.profileN.Add(1)
	if f.release != nil {
		<-f.release
	}
	if f.profileErr != nil {
		return upstream.Profile{}, f.profileErr
	}
	return upstream.Profile{Normalized: []float64{float64(step)}}, nil
}

func (f *fakeModels) Ping(context.Context) error { return f.pingErr }

const pdbLine = "ATOM      2  CA  ALA A   1       1.000   2.000   3.000  1.00  0.00\n"

func newService(t *testing.T, models *fakeModels, opts Options) *Service {
	t.Helper()
	cat, err := protein.NewCatalog(fstest.MapFS{
		"AAA.pdb": {Data: []byte(pdbLine)},
		"BBB.pdb": {Data: []byte(pdbLine)},
	})
	if err != nil {
		t.Fatal(err)
	}
	return New(models, cat, opts)
}

func baseModels() *fakeModels {
	return &fakeModels{checkpoints: []upstream.Checkpoint{{Step: 1}, {Step: 5}}}
}

func TestCheckpointsAreCachedWithinTTLAndRefreshedAfter(t *testing.T) {
	now := time.Unix(1000, 0)
	models := baseModels()
	svc := newService(t, models, Options{CheckpointTTL: time.Minute, ProfileCacheSize: 4, Now: func() time.Time { return now }})
	ctx := context.Background()
	for i := 0; i < 3; i++ {
		if _, err := svc.Checkpoints(ctx); err != nil {
			t.Fatal(err)
		}
	}
	if models.checkpointN.Load() != 1 {
		t.Fatalf("expected one upstream call, got %d", models.checkpointN.Load())
	}
	now = now.Add(2 * time.Minute)
	if _, err := svc.Checkpoints(ctx); err != nil || models.checkpointN.Load() != 2 {
		t.Fatalf("expected refresh, calls=%d err=%v", models.checkpointN.Load(), err)
	}
}

func TestStaleCheckpointsAreServedWhenUpstreamFails(t *testing.T) {
	now := time.Unix(1000, 0)
	models := baseModels()
	svc := newService(t, models, Options{CheckpointTTL: time.Second, ProfileCacheSize: 4, Now: func() time.Time { return now }})
	if _, err := svc.Checkpoints(context.Background()); err != nil {
		t.Fatal(err)
	}
	now = now.Add(time.Hour)
	models.checkpointErr = upstream.ErrUnavailable
	got, err := svc.Checkpoints(context.Background())
	if err != nil || len(got) != 2 {
		t.Fatalf("expected stale data, got %v %v", got, err)
	}
}

func TestCheckpointsErrorWhenNothingCached(t *testing.T) {
	models := baseModels()
	models.checkpointErr = upstream.ErrUnavailable
	svc := newService(t, models, Options{CheckpointTTL: time.Minute, ProfileCacheSize: 4})
	if _, err := svc.Checkpoints(context.Background()); !errors.Is(err, upstream.ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
}

func TestProfileIsCachedPerProteinAndStep(t *testing.T) {
	models := baseModels()
	svc := newService(t, models, Options{CheckpointTTL: time.Minute, ProfileCacheSize: 4})
	ctx := context.Background()
	for i := 0; i < 3; i++ {
		p, err := svc.Profile(ctx, "AAA", 5)
		if err != nil || p.Normalized[0] != 5 {
			t.Fatalf("got %+v %v", p, err)
		}
	}
	if models.profileN.Load() != 1 {
		t.Fatalf("expected one upstream call, got %d", models.profileN.Load())
	}
}

func TestProfileRejectsUnknownProteinAndStep(t *testing.T) {
	svc := newService(t, baseModels(), Options{CheckpointTTL: time.Minute, ProfileCacheSize: 4})
	if _, err := svc.Profile(context.Background(), "ZZZ", 1); !errors.Is(err, ErrProteinNotFound) {
		t.Fatalf("got %v", err)
	}
	if _, err := svc.Profile(context.Background(), "AAA", 99); !errors.Is(err, ErrStepNotFound) {
		t.Fatalf("got %v", err)
	}
}

func TestProfileErrorsAreNotCached(t *testing.T) {
	models := baseModels()
	models.profileErr = upstream.ErrUnavailable
	svc := newService(t, models, Options{CheckpointTTL: time.Minute, ProfileCacheSize: 4})
	for i := 0; i < 2; i++ {
		if _, err := svc.Profile(context.Background(), "AAA", 1); !errors.Is(err, upstream.ErrUnavailable) {
			t.Fatalf("got %v", err)
		}
	}
	if models.profileN.Load() != 2 {
		t.Fatalf("failed calls must be retried, got %d", models.profileN.Load())
	}
}

func TestProfilePropagatesCheckpointListError(t *testing.T) {
	models := baseModels()
	models.checkpointErr = upstream.ErrUnavailable
	svc := newService(t, models, Options{CheckpointTTL: time.Minute, ProfileCacheSize: 4})
	if _, err := svc.Profile(context.Background(), "AAA", 1); !errors.Is(err, upstream.ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
}

func TestConcurrentIdenticalProfileRequestsShareOneUpstreamCall(t *testing.T) {
	models := baseModels()
	models.release = make(chan struct{})
	svc := newService(t, models, Options{CheckpointTTL: time.Minute, ProfileCacheSize: 4})
	var wg sync.WaitGroup
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if _, err := svc.Profile(context.Background(), "AAA", 1); err != nil {
				t.Error(err)
			}
		}()
	}
	time.Sleep(50 * time.Millisecond)
	close(models.release)
	wg.Wait()
	if models.profileN.Load() != 1 {
		t.Fatalf("expected deduplicated call, got %d", models.profileN.Load())
	}
}

func TestProfileCacheEvictsLeastRecentlyUsed(t *testing.T) {
	models := baseModels()
	svc := newService(t, models, Options{CheckpointTTL: time.Minute, ProfileCacheSize: 2})
	ctx := context.Background()
	_, _ = svc.Profile(ctx, "AAA", 1) // cache: AAA/1
	_, _ = svc.Profile(ctx, "AAA", 5) // cache: AAA/1, AAA/5
	_, _ = svc.Profile(ctx, "AAA", 1) // touch AAA/1
	_, _ = svc.Profile(ctx, "BBB", 1) // evicts AAA/5
	before := models.profileN.Load()
	_, _ = svc.Profile(ctx, "AAA", 1) // still cached
	if models.profileN.Load() != before {
		t.Fatal("AAA/1 should still be cached")
	}
	_, _ = svc.Profile(ctx, "AAA", 5) // was evicted
	if models.profileN.Load() != before+1 {
		t.Fatal("AAA/5 should have been evicted")
	}
}

func TestProteinsAndLookup(t *testing.T) {
	svc := newService(t, baseModels(), Options{CheckpointTTL: time.Minute, ProfileCacheSize: 1})
	if list := svc.Proteins(); len(list) != 2 || list[0].Name != "AAA" {
		t.Fatalf("got %+v", list)
	}
	if _, err := svc.Protein("AAA"); err != nil {
		t.Fatal(err)
	}
	if _, err := svc.Protein("nope"); !errors.Is(err, ErrProteinNotFound) {
		t.Fatalf("got %v", err)
	}
}

func TestReadyReflectsUpstreamHealth(t *testing.T) {
	models := baseModels()
	svc := newService(t, models, Options{CheckpointTTL: time.Minute, ProfileCacheSize: 1})
	if err := svc.Ready(context.Background()); err != nil {
		t.Fatal(err)
	}
	models.pingErr = upstream.ErrUnavailable
	if err := svc.Ready(context.Background()); !errors.Is(err, upstream.ErrUnavailable) {
		t.Fatalf("got %v", err)
	}
}

func TestDefaultsApplyWhenOptionsAreZero(t *testing.T) {
	svc := newService(t, baseModels(), Options{})
	if _, err := svc.Checkpoints(context.Background()); err != nil {
		t.Fatal(err)
	}
	if _, err := svc.Profile(context.Background(), "AAA", 1); err != nil {
		t.Fatal(err)
	}
}

func TestLRUUpdatesExistingKeyInPlace(t *testing.T) {
	c := newLRU(2)
	c.put("k", upstream.Profile{Normalized: []float64{1}})
	c.put("k", upstream.Profile{Normalized: []float64{2}})
	got, ok := c.get("k")
	if !ok || got.Normalized[0] != 2 || c.order.Len() != 1 {
		t.Fatalf("got %+v ok=%v len=%d", got, ok, c.order.Len())
	}
}
