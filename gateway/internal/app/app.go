// Package app wires configuration, adapters and the HTTP stack into the gateway's commands.
package app

import (
	"context"
	"flag"
	"fmt"
	"io"
	"log/slog"
	"net"
	"os"
	"time"

	"github.com/salgue441/aminoscope/gateway/internal/api"
	"github.com/salgue441/aminoscope/gateway/internal/config"
	"github.com/salgue441/aminoscope/gateway/internal/export"
	"github.com/salgue441/aminoscope/gateway/internal/protein"
	"github.com/salgue441/aminoscope/gateway/internal/results"
	"github.com/salgue441/aminoscope/gateway/internal/server"
	"github.com/salgue441/aminoscope/gateway/internal/service"
	"github.com/salgue441/aminoscope/gateway/internal/upstream"
)

// Run executes a command: "serve" (the default) or "export".
func Run(ctx context.Context, args []string, getenv func(string) string, stdout, stderr io.Writer) error {
	cmd := "serve"
	if len(args) > 0 {
		cmd, args = args[0], args[1:]
	}
	if cmd != "serve" && cmd != "export" {
		return fmt.Errorf("unknown command %q (expected serve or export)", cmd)
	}
	cfg, err := config.Load(getenv)
	if err != nil {
		return err
	}
	log := newLogger(cfg.LogLevel, stderr)
	catalog, err := protein.Embedded()
	if err != nil {
		return err
	}
	models := upstream.NewHTTPClient(cfg.ModelURL, cfg.RequestTimeout)
	svc := service.New(models, catalog, service.Options{CheckpointTTL: cfg.CheckpointTTL, ProfileCacheSize: cfg.ProfileCacheSize})

	if cmd == "export" {
		return runExport(ctx, args, svc, stdout)
	}
	handler := api.New(svc, results.NewStore(cfg.ResultsPath), api.Options{
		CORSOrigins: cfg.CORSOrigins, RateRPS: cfg.RateRPS, RateBurst: cfg.RateBurst,
		Timeout: cfg.RequestTimeout, Logger: log,
	})
	ln, err := net.Listen("tcp", cfg.Addr)
	if err != nil {
		return err
	}
	log.Info("gateway listening", "addr", ln.Addr().String(), "model", cfg.ModelURL)
	return server.Serve(ctx, ln, handler, 10*time.Second)
}

func runExport(ctx context.Context, args []string, svc *service.Service, stdout io.Writer) error {
	fs := flag.NewFlagSet("export", flag.ContinueOnError)
	out := fs.String("out", "", "write the demo document to this file (default: stdout)")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if *out == "" {
		return export.Demo(ctx, svc, stdout)
	}
	file, err := os.Create(*out)
	if err != nil {
		return err
	}
	if err := export.Demo(ctx, svc, file); err != nil {
		_ = file.Close()
		_ = os.Remove(*out)
		return err
	}
	return file.Close()
}

func newLogger(level string, w io.Writer) *slog.Logger {
	var l slog.Level
	_ = l.UnmarshalText([]byte(level))
	return slog.New(slog.NewJSONHandler(w, &slog.HandlerOptions{Level: l}))
}
