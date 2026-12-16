package config

import (
	"testing"
	"time"
)

func env(values map[string]string) func(string) string {
	return func(key string) string { return values[key] }
}

func TestDefaults(t *testing.T) {
	cfg, err := Load(env(nil))
	if err != nil {
		t.Fatal(err)
	}
	if cfg.Addr != ":8080" || cfg.ModelURL != "http://127.0.0.1:8001" || cfg.RateRPS != 20 || cfg.RateBurst != 40 {
		t.Fatalf("unexpected defaults %+v", cfg)
	}
	if cfg.RequestTimeout != 15*time.Second || cfg.CheckpointTTL != 30*time.Second || cfg.ProfileCacheSize != 512 {
		t.Fatalf("unexpected defaults %+v", cfg)
	}
	if len(cfg.CORSOrigins) != 1 || cfg.CORSOrigins[0] != "http://localhost:3000" {
		t.Fatalf("cors %v", cfg.CORSOrigins)
	}
}

func TestOverridesFromEnvironment(t *testing.T) {
	cfg, err := Load(env(map[string]string{
		"GATEWAY_ADDR": ":9000", "MODEL_URL": "http://model:1", "RESULTS_PATH": "/r.json",
		"CORS_ORIGINS": "https://a.example, https://b.example", "RATE_LIMIT_RPS": "5.5", "RATE_LIMIT_BURST": "9",
		"REQUEST_TIMEOUT": "3s", "CHECKPOINT_TTL": "1m", "PROFILE_CACHE_SIZE": "10", "LOG_LEVEL": "debug",
	}))
	if err != nil {
		t.Fatal(err)
	}
	if cfg.Addr != ":9000" || cfg.ResultsPath != "/r.json" || cfg.RateRPS != 5.5 || cfg.RateBurst != 9 {
		t.Fatalf("%+v", cfg)
	}
	if len(cfg.CORSOrigins) != 2 || cfg.CORSOrigins[1] != "https://b.example" || cfg.LogLevel != "debug" {
		t.Fatalf("%+v", cfg)
	}
	if cfg.RequestTimeout != 3*time.Second || cfg.CheckpointTTL != time.Minute || cfg.ProfileCacheSize != 10 {
		t.Fatalf("%+v", cfg)
	}
}

func TestInvalidValuesAreRejectedWithTheVariableName(t *testing.T) {
	bad := map[string]string{
		"RATE_LIMIT_RPS": "fast", "RATE_LIMIT_BURST": "-1", "REQUEST_TIMEOUT": "soon",
		"CHECKPOINT_TTL": "x", "PROFILE_CACHE_SIZE": "0", "LOG_LEVEL": "chatty", "MODEL_URL": "not a url",
	}
	for key, value := range bad {
		_, err := Load(env(map[string]string{key: value}))
		if err == nil {
			t.Errorf("%s=%s should be rejected", key, value)
		}
	}
}
