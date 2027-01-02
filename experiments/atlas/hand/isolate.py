"""Linux-only test harness for a clean, network-disabled controller subprocess."""

import ctypes as ct
import errno
import os
import socket
import sys


def deny_network():
    so = ct.CDLL("libseccomp.so.2")
    so.seccomp_init.restype = ct.c_void_p
    so.seccomp_rule_add.argtypes = [ct.c_void_p, ct.c_uint32, ct.c_int, ct.c_uint]
    so.seccomp_syscall_resolve_name.argtypes = [ct.c_char_p]
    so.seccomp_load.argtypes = [ct.c_void_p]
    so.seccomp_release.argtypes = [ct.c_void_p]
    rules = so.seccomp_init(0x7FFF0000)  # allow by default, add EPERM rules for networking
    if not rules:
        raise RuntimeError("seccomp initialization failed")
    names = "socket socketpair connect accept accept4 bind listen recvfrom recvmsg recvmmsg sendmsg sendto sendmmsg socketcall io_uring_setup"
    for name in names.split():
        nr = so.seccomp_syscall_resolve_name(name.encode())
        if nr >= 0 and so.seccomp_rule_add(rules, 0x00050000 | errno.EPERM, nr, 0):
            raise RuntimeError(f"could not deny {name}")
    if so.seccomp_load(rules):
        raise RuntimeError("seccomp filter was not installed")
    so.seccomp_release(rules)
    for family in [socket.AF_INET, socket.AF_INET6, socket.AF_UNIX]:
        try:
            sock = socket.socket(family, socket.SOCK_STREAM)
        except PermissionError as err:
            if err.errno == errno.EPERM:
                continue
            raise
        sock.close()
        raise RuntimeError("socket creation should have failed")
    print(
        "Network denied. Socket probes EPERM x3. Starting with an empty environment.",
        file=sys.stderr,
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Pass the executable and arguments.")
    deny_network()
    os.execve(sys.argv[1], sys.argv[1:], {})
