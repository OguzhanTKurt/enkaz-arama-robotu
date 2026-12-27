package main

import (
	"os/exec"
	"syscall"
)

// pencereGizle komut çalışırken siyah konsol penceresi açılmasını önler.
func pencereGizle(k *exec.Cmd) {
	k.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000} // CREATE_NO_WINDOW
}
