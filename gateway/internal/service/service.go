// Package service composes structures and model output, with caching and request coalescing.
package service

import (
	"container/list"
	"context"
	"errors"
	"fmt"
	"sync"
	"time"

	"golang.org/x/sync/singleflight"

	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

// Domain errors surfaced by the service.
var (
	ErrProteinNotFound = errors.New("protein not found")
	ErrStepNotFound    = errors.New("checkpoint step not found")
)

// Options tunes caching. Zero values select sensible defaults.
type Options struct {
	CheckpointTTL    time.Duration
	ProfileCacheSize int
	Now              func() time.Time
}

// Service is the gateway's application layer.
type Service struct {
	models  upstream.ModelClient
	catalog *protein.Catalog
	opts    Options

	mu            sync.Mutex
	checkpoints   []upstream.Checkpoint
	checkpointsAt time.Time

	profiles *lru
	flight   singleflight.Group
}

// New builds a Service.
func New(models upstream.ModelClient, catalog *protein.Catalog, opts Options) *Service {
	if opts.CheckpointTTL <= 0 {
		opts.CheckpointTTL = 30 * time.Second
	}
	if opts.ProfileCacheSize <= 0 {
		opts.ProfileCacheSize = 512
	}
	if opts.Now == nil {
		opts.Now = time.Now
	}
	return &Service{models: models, catalog: catalog, opts: opts, profiles: newLRU(opts.ProfileCacheSize)}
}

// Proteins lists the available example proteins.
func (s *Service) Proteins() []protein.Summary { return s.catalog.List() }

// Protein returns one example with its structure.
func (s *Service) Protein(name string) (protein.Example, error) {
	ex, ok := s.catalog.Get(name)
	if !ok {
		return protein.Example{}, fmt.Errorf("%w: %s", ErrProteinNotFound, name)
	}
	return ex, nil
}

// Ready reports whether the model service answers.
func (s *Service) Ready(ctx context.Context) error { return s.models.Ping(ctx) }

// Checkpoints returns the model's checkpoints, cached for CheckpointTTL. When a refresh
// fails the last known list is served, so the UI keeps working through a model-service blip.
func (s *Service) Checkpoints(ctx context.Context) ([]upstream.Checkpoint, error) {
	s.mu.Lock()
	fresh := s.checkpoints != nil && s.opts.Now().Sub(s.checkpointsAt) < s.opts.CheckpointTTL
	stale := s.checkpoints
	s.mu.Unlock()
	if fresh {
		return stale, nil
	}
	list, err := s.models.Checkpoints(ctx)
	if err != nil {
		if stale != nil {
			return stale, nil
		}
		return nil, err
	}
	s.mu.Lock()
	s.checkpoints, s.checkpointsAt = list, s.opts.Now()
	s.mu.Unlock()
	return list, nil
}

// Profile returns the per-residue sensitivity of a named protein at a checkpoint step.
func (s *Service) Profile(ctx context.Context, name string, step int) (upstream.Profile, error) {
	ex, err := s.Protein(name)
	if err != nil {
		return upstream.Profile{}, err
	}
	checkpoints, err := s.Checkpoints(ctx)
	if err != nil {
		return upstream.Profile{}, err
	}
	if !hasStep(checkpoints, step) {
		return upstream.Profile{}, fmt.Errorf("%w: %d", ErrStepNotFound, step)
	}
	key := fmt.Sprintf("%s/%d", name, step)
	if p, ok := s.profiles.get(key); ok {
		return p, nil
	}
	value, err, _ := s.flight.Do(key, func() (any, error) {
		p, err := s.models.Profile(context.WithoutCancel(ctx), ex.Structure.Sequence, step)
		if err == nil {
			s.profiles.put(key, p)
		}
		return p, err
	})
	if err != nil {
		return upstream.Profile{}, err
	}
	return value.(upstream.Profile), nil
}

func hasStep(checkpoints []upstream.Checkpoint, step int) bool {
	for _, c := range checkpoints {
		if c.Step == step {
			return true
		}
	}
	return false
}

// lru is a small, concurrency-safe least-recently-used cache.
type lru struct {
	mu    sync.Mutex
	limit int
	order *list.List
	items map[string]*list.Element
}

type entry struct {
	key   string
	value upstream.Profile
}

func newLRU(limit int) *lru {
	return &lru{limit: limit, order: list.New(), items: map[string]*list.Element{}}
}

func (c *lru) get(key string) (upstream.Profile, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	el, ok := c.items[key]
	if !ok {
		return upstream.Profile{}, false
	}
	c.order.MoveToFront(el)
	return el.Value.(*entry).value, true
}

func (c *lru) put(key string, value upstream.Profile) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if el, ok := c.items[key]; ok {
		el.Value.(*entry).value = value
		c.order.MoveToFront(el)
		return
	}
	c.items[key] = c.order.PushFront(&entry{key, value})
	if c.order.Len() > c.limit {
		oldest := c.order.Back()
		c.order.Remove(oldest)
		delete(c.items, oldest.Value.(*entry).key)
	}
}
