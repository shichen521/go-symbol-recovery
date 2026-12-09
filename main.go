package main

import (
	"fmt"
	"os"
)

//go:noinline
func secretFlag(n int) int {
	return n*7 + 42
}

//go:noinline
func add(a, b int) int {
	return secretFlag(a) + b
}

func main() {
	v := add(3, 4)
	fmt.Println("GO_RE_SYMBOL_OK", v, os.Args[0])
}
