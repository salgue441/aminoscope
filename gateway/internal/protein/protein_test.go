package protein

import (
	"fmt"
	"math"
	"strings"
	"testing"
	"testing/fstest"
)

func atom(serial int, name, res, chain string, num int, x, y, z float64, alt, record string) string {
	if alt == "" {
		alt = " "
	}
	if record == "" {
		record = "ATOM  "
	}
	return fmt.Sprintf("%s%5d %-4s%s%3s %s%4d    %8.3f%8.3f%8.3f  1.00  0.00\n",
		record, serial, name, alt, res, chain, num, x, y, z)
}

func samplePDB() string {
	return atom(1, "N", "MET", "A", 1, 0, 0, 0, "", "") +
		atom(2, "CA", "MET", "A", 1, 1, 2, 3, "", "") +
		atom(3, "CA", "LYS", "A", 2, 4, 5, 6, "", "") +
		atom(4, "CA", "GLY", "B", 1, 9, 9, 9, "", "") +
		atom(5, "O", "HOH", "A", 50, 7, 7, 7, "", "HETATM") +
		"TER\n"
}

func TestParseExtractsFirstChainCATrace(t *testing.T) {
	s, err := ParseCATrace(strings.NewReader(samplePDB()), "")
	if err != nil {
		t.Fatal(err)
	}
	if s.Sequence != "MK" || len(s.Coords) != 2 {
		t.Fatalf("got %q with %d coords", s.Sequence, len(s.Coords))
	}
	if s.Coords[1] != [3]float64{4, 5, 6} || s.ResidueNumbers[1] != 2 {
		t.Fatalf("bad second residue: %v %v", s.Coords[1], s.ResidueNumbers)
	}
}

func TestParseSelectsRequestedChain(t *testing.T) {
	s, err := ParseCATrace(strings.NewReader(samplePDB()), "B")
	if err != nil || s.Sequence != "G" {
		t.Fatalf("got %q, %v", s.Sequence, err)
	}
}

func TestParseKeepsOnlyAlternateLocationA(t *testing.T) {
	text := atom(1, "CA", "ALA", "A", 1, 0, 0, 0, "A", "") + atom(2, "CA", "ALA", "A", 1, 5, 5, 5, "B", "")
	s, err := ParseCATrace(strings.NewReader(text), "")
	if err != nil || len(s.Coords) != 1 {
		t.Fatalf("got %d coords, %v", len(s.Coords), err)
	}
}

func TestParseStopsAfterFirstModel(t *testing.T) {
	text := atom(1, "CA", "ALA", "A", 1, 0, 0, 0, "", "") + "ENDMDL\n" + atom(2, "CA", "GLY", "A", 1, 1, 1, 1, "", "")
	s, _ := ParseCATrace(strings.NewReader(text), "")
	if s.Sequence != "A" {
		t.Fatalf("got %q", s.Sequence)
	}
}

func TestParseMapsSelenomethionineAndSkipsUnknownResidues(t *testing.T) {
	text := atom(1, "CA", "MSE", "A", 1, 0, 0, 0, "", "") + atom(2, "CA", "UNK", "A", 2, 1, 1, 1, "", "")
	s, _ := ParseCATrace(strings.NewReader(text), "")
	if s.Sequence != "M" {
		t.Fatalf("got %q", s.Sequence)
	}
}

func TestParseDeduplicatesInsertionCodeResidues(t *testing.T) {
	line := atom(1, "CA", "ALA", "A", 1, 0, 0, 0, "", "")
	if s, _ := ParseCATrace(strings.NewReader(line+line), ""); len(s.Coords) != 1 {
		t.Fatalf("duplicate residue kept: %d", len(s.Coords))
	}
}

func TestParseRejectsEmptyAndMalformed(t *testing.T) {
	if _, err := ParseCATrace(strings.NewReader("HEADER nothing\n"), ""); err == nil {
		t.Fatal("expected error for no C-alpha atoms")
	}
	bad := "ATOM      2  CA  ALA A   1       x.xx   2.000   3.000  1.00  0.00\n"
	if _, err := ParseCATrace(strings.NewReader(bad), ""); err == nil {
		t.Fatal("expected error for malformed coordinates")
	}
	short := "ATOM      2  CA  ALA A\n"
	if _, err := ParseCATrace(strings.NewReader(short), ""); err == nil {
		t.Fatal("expected error for truncated record")
	}
}

func TestNormalizedCentresAndScalesToUnitRadius(t *testing.T) {
	s, _ := ParseCATrace(strings.NewReader(samplePDB()), "")
	n := s.Normalized()
	var cx, cy, cz, maxR float64
	for _, c := range n.Coords {
		cx += c[0]
		cy += c[1]
		cz += c[2]
		maxR = math.Max(maxR, math.Sqrt(c[0]*c[0]+c[1]*c[1]+c[2]*c[2]))
	}
	if math.Abs(cx)+math.Abs(cy)+math.Abs(cz) > 1e-9 || math.Abs(maxR-1) > 1e-9 {
		t.Fatalf("centroid %v,%v,%v maxR %v", cx, cy, cz, maxR)
	}
}

func TestNormalizedSinglePointDoesNotDivideByZero(t *testing.T) {
	s := Structure{Sequence: "M", Coords: [][3]float64{{3, 3, 3}}}
	if n := s.Normalized(); n.Coords[0] != [3]float64{0, 0, 0} {
		t.Fatalf("got %v", n.Coords[0])
	}
}

func TestCatalogFromFSListsSortedExamplesWithTitles(t *testing.T) {
	fsys := fstest.MapFS{
		"b.pdb":    {Data: []byte("REMARK   1 B: Second protein, somewhere\n" + atom(1, "CA", "ALA", "A", 1, 0, 0, 0, "", ""))},
		"a.pdb":    {Data: []byte(atom(1, "CA", "GLY", "A", 1, 0, 0, 0, "", "") + atom(2, "CA", "GLY", "A", 2, 1, 0, 0, "", ""))},
		"skip.txt": {Data: []byte("ignored")},
	}
	c, err := NewCatalog(fsys)
	if err != nil {
		t.Fatal(err)
	}
	list := c.List()
	if len(list) != 2 || list[0].Name != "a" || list[1].Name != "b" {
		t.Fatalf("unexpected list %+v", list)
	}
	if list[0].Length != 2 || list[0].Title != "a" {
		t.Fatalf("untitled example should fall back to its name: %+v", list[0])
	}
	if list[1].Title != "Second protein, somewhere" {
		t.Fatalf("title %q", list[1].Title)
	}
}

func TestCatalogGetAndMissing(t *testing.T) {
	c, _ := NewCatalog(fstest.MapFS{"x.pdb": {Data: []byte(atom(1, "CA", "ALA", "A", 1, 0, 0, 0, "", ""))}})
	if ex, ok := c.Get("x"); !ok || ex.Structure.Sequence != "A" {
		t.Fatalf("get x: %+v %v", ex, ok)
	}
	if _, ok := c.Get("nope"); ok {
		t.Fatal("unexpected hit")
	}
}

func TestCatalogRejectsUnparseableExample(t *testing.T) {
	if _, err := NewCatalog(fstest.MapFS{"bad.pdb": {Data: []byte("nothing")}}); err == nil {
		t.Fatal("expected error")
	}
}

func TestEmbeddedExamplesAreTheThreeBundledStructures(t *testing.T) {
	c, err := Embedded()
	if err != nil {
		t.Fatal(err)
	}
	names := []string{}
	for _, s := range c.List() {
		names = append(names, s.Name)
	}
	if strings.Join(names, ",") != "1BTL,1EMA,1PGA" {
		t.Fatalf("got %v", names)
	}
	gb1, _ := c.Get("1PGA")
	if !strings.HasPrefix(gb1.Structure.Sequence, "MTYKLILNGKTLKGETTTEAVDAATAEKVFKQYANDNGVDGEWTYDDATKTFTVTE") {
		t.Fatalf("GB1 sequence %q", gb1.Structure.Sequence)
	}
	if gb1.Title == "1PGA" {
		t.Fatal("embedded example should carry its REMARK title")
	}
}
