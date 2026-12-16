// Package config loads gateway settings from the environment.
package config

import (
	"fmt"
	"net/url"
	"strconv"
	"strings"
	"time"
)

// Config holds every tunable of the gateway.
type Config struct {
	Addr             string
	ModelURL         string
	ResultsPath      string
	CORSOrigins      []string
	RateRPS          float64
	RateBurst        int
	RequestTimeout   time.Duration
	CheckpointTTL    time.Duration
	ProfileCacheSize int
	LogLevel         string
}

// Load reads configuration through getenv (os.Getenv in production).
func Load(getenv func(string) string) (Config, error) {
	var err error
	str := func(key, def string) string {
		if v := strings.TrimSpace(getenv(key)); v != "" {
			return v
		}
		return def
	}
	collect := func(e error) {
		if err == nil {
			err = e
		}
	}
	cfg := Config{
		Addr:        str("GATEWAY_ADDR", ":8080"),
		ModelURL:    str("MODEL_URL", "http://127.0.0.1:8001"),
		ResultsPath: str("RESULTS_PATH", "../docs/results.json"),
		LogLevel:    str("LOG_LEVEL", "info"),
	}
	for _, origin := range strings.Split(str("CORS_ORIGINS", "http://localhost:3000"), ",") {
		if origin = strings.TrimSpace(origin); origin != "" {
			cfg.CORSOrigins = append(cfg.CORSOrigins, origin)
		}
	}

	if u, e := url.ParseRequestURI(cfg.ModelURL); e != nil || u.Host == "" {
		collect(fmt.Errorf("MODEL_URL: %q is not an absolute URL", cfg.ModelURL))
	}
	switch cfg.LogLevel {
	case "debug", "info", "warn", "error":
	default:
		collect(fmt.Errorf("LOG_LEVEL: %q must be debug, info, warn or error", cfg.LogLevel))
	}
	rps, e := strconv.ParseFloat(str("RATE_LIMIT_RPS", "20"), 64)
	if e != nil || rps <= 0 {
		collect(fmt.Errorf("RATE_LIMIT_RPS: must be a positive number"))
	}
	cfg.RateRPS = rps
	burst, e := strconv.Atoi(str("RATE_LIMIT_BURST", "40"))
	if e != nil || burst < 1 {
		collect(fmt.Errorf("RATE_LIMIT_BURST: must be a positive integer"))
	}
	cfg.RateBurst = burst
	size, e := strconv.Atoi(str("PROFILE_CACHE_SIZE", "512"))
	if e != nil || size < 1 {
		collect(fmt.Errorf("PROFILE_CACHE_SIZE: must be a positive integer"))
	}
	cfg.ProfileCacheSize = size
	for _, d := range []struct {
		key string
		def string
		dst *time.Duration
	}{
		{"REQUEST_TIMEOUT", "15s", &cfg.RequestTimeout},
		{"CHECKPOINT_TTL", "30s", &cfg.CheckpointTTL},
	} {
		v, e := time.ParseDuration(str(d.key, d.def))
		if e != nil || v <= 0 {
			collect(fmt.Errorf("%s: must be a positive duration such as 15s", d.key))
		}
		*d.dst = v
	}
	return cfg, err
}
