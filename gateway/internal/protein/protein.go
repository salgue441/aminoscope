// Package protein parses PDB C-alpha traces and serves the bundled example structures.
package protein

import (
	"bufio"
	"embed"
	"fmt"
	"io"
	"io/fs"
	"math"
	"regexp"
	"sort"
	"strconv"
	"strings"
)

//go:embed examples/*.pdb
var embedded embed.FS

var threeToOne = map[string]byte{
	"ALA": 'A', "CYS": 'C', "ASP": 'D', "GLU": 'E', "PHE": 'F', "GLY": 'G', "HIS": 'H',
	"ILE": 'I', "LYS": 'K', "LEU": 'L', "MET": 'M', "ASN": 'N', "PRO": 'P', "GLN": 'Q',
	"ARG": 'R', "SER": 'S', "THR": 'T', "VAL": 'V', "TRP": 'W', "TYR": 'Y', "MSE": 'M',
}

var titleRemark = regexp.MustCompile(`^REMARK\s+1\s+\S+:\s*(.+?)\s*$`)

// Structure is the C-alpha trace of one chain.
type Structure struct {
	Sequence       string
	Coords         [][3]float64
	ResidueNumbers []int
}

// ParseCATrace reads the C-alpha atoms of one chain (the first one when chain is empty)
// from the first model of a PDB file.
func ParseCATrace(r io.Reader, chain string) (Structure, error) {
	var s Structure
	var letters []byte
	seen := map[string]bool{}
	scanner := bufio.NewScanner(r)
	scanner.Buffer(make([]byte, 0, 64*1024), 1<<20)
	for scanner.Scan() {
		line := scanner.Text()
		if strings.HasPrefix(line, "ENDMDL") {
			break
		}
		if !strings.HasPrefix(line, "ATOM") {
			continue
		}
		if len(line) < 54 {
			return Structure{}, fmt.Errorf("truncated ATOM record: %q", line)
		}
		if strings.TrimSpace(line[12:16]) != "CA" || (line[16] != ' ' && line[16] != 'A') {
			continue
		}
		residue, known := threeToOne[line[17:20]]
		lineChain := line[21:22]
		if chain == "" {
			chain = lineChain
		}
		number, err := strconv.Atoi(strings.TrimSpace(line[22:26]))
		if err != nil {
			return Structure{}, fmt.Errorf("bad residue number in %q: %w", line, err)
		}
		key := fmt.Sprintf("%d%s", number, line[26:27])
		if lineChain != chain || !known || seen[key] {
			continue
		}
		xyz, err := parseXYZ(line)
		if err != nil {
			return Structure{}, err
		}
		seen[key] = true
		letters = append(letters, residue)
		s.Coords = append(s.Coords, xyz)
		s.ResidueNumbers = append(s.ResidueNumbers, number)
	}
	if err := scanner.Err(); err != nil {
		return Structure{}, err
	}
	if len(letters) == 0 {
		return Structure{}, fmt.Errorf("no C-alpha atoms found")
	}
	s.Sequence = string(letters)
	return s, nil
}

func parseXYZ(line string) ([3]float64, error) {
	var xyz [3]float64
	for i, start := range []int{30, 38, 46} {
		v, err := strconv.ParseFloat(strings.TrimSpace(line[start:start+8]), 64)
		if err != nil {
			return xyz, fmt.Errorf("bad coordinate in %q: %w", line, err)
		}
		xyz[i] = v
	}
	return xyz, nil
}

// Normalized centres the trace on its centroid and scales it so the farthest residue is at radius 1.
func (s Structure) Normalized() Structure {
	n := len(s.Coords)
	var centroid [3]float64
	for _, c := range s.Coords {
		for k := 0; k < 3; k++ {
			centroid[k] += c[k] / float64(n)
		}
	}
	out := Structure{Sequence: s.Sequence, ResidueNumbers: s.ResidueNumbers, Coords: make([][3]float64, n)}
	radius := 0.0
	for i, c := range s.Coords {
		for k := 0; k < 3; k++ {
			out.Coords[i][k] = c[k] - centroid[k]
		}
		radius = math.Max(radius, math.Sqrt(out.Coords[i][0]*out.Coords[i][0]+out.Coords[i][1]*out.Coords[i][1]+out.Coords[i][2]*out.Coords[i][2]))
	}
	if radius == 0 {
		radius = 1
	}
	for i := range out.Coords {
		for k := 0; k < 3; k++ {
			out.Coords[i][k] /= radius
		}
	}
	return out
}

// Summary is the list-view description of an example.
type Summary struct {
	Name   string
	Title  string
	Length int
}

// Example is a named, parsed structure.
type Example struct {
	Name      string
	Title     string
	Structure Structure
}

// Catalog holds the available example structures.
type Catalog struct {
	examples map[string]Example
	names    []string
}

// NewCatalog parses every *.pdb file in fsys.
func NewCatalog(fsys fs.FS) (*Catalog, error) {
	entries, err := fs.Glob(fsys, "*.pdb")
	if err != nil {
		return nil, err
	}
	c := &Catalog{examples: map[string]Example{}}
	for _, path := range entries {
		data, err := fs.ReadFile(fsys, path)
		if err != nil {
			return nil, err
		}
		structure, err := ParseCATrace(strings.NewReader(string(data)), "")
		if err != nil {
			return nil, fmt.Errorf("%s: %w", path, err)
		}
		name := strings.TrimSuffix(path, ".pdb")
		c.examples[name] = Example{Name: name, Title: titleOf(name, string(data)), Structure: structure}
		c.names = append(c.names, name)
	}
	sort.Strings(c.names)
	return c, nil
}

func titleOf(name, text string) string {
	for _, line := range strings.Split(text, "\n") {
		if m := titleRemark.FindStringSubmatch(line); m != nil {
			return m[1]
		}
	}
	return name
}

// Embedded returns the catalog of structures compiled into the binary.
func Embedded() (*Catalog, error) {
	sub, err := fs.Sub(embedded, "examples")
	if err != nil {
		return nil, err
	}
	return NewCatalog(sub)
}

// List describes every example in name order.
func (c *Catalog) List() []Summary {
	out := make([]Summary, 0, len(c.names))
	for _, name := range c.names {
		ex := c.examples[name]
		out = append(out, Summary{Name: name, Title: ex.Title, Length: len(ex.Structure.Sequence)})
	}
	return out
}

// Get returns one example by name.
func (c *Catalog) Get(name string) (Example, bool) {
	ex, ok := c.examples[name]
	return ex, ok
}
