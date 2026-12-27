// Maintainer-only adapter. Run with the pinned iDriveDeck layout.go.
// This computes each supported panel once so the installer needs no Go runtime.
package main

import (
	"fmt"
	"os"
	"path/filepath"
)

type panel struct{ width, height int }

func main() {
	files, err := filepath.Glob("*.tar")
	if err != nil || len(files) == 0 {
		panic("missing EntryNav2 kits")
	}
	for _, p := range []panel{{800, 480}, {1440, 540}} {
		dir := fmt.Sprintf("%dx%d", p.width, p.height)
		if err := os.Mkdir(dir, 0700); err != nil {
			panic(err)
		}
		for _, name := range files {
			input, err := os.ReadFile(name)
			if err != nil {
				panic(err)
			}
			output, err := fitEntryArchive(input, p)
			if err != nil {
				panic(err)
			}
			if err := os.WriteFile(filepath.Join(dir, name), output, 0600); err != nil {
				panic(err)
			}
		}
	}
}
