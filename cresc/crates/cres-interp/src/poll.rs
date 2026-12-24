//! Warten, bis Sockets bereit sind (`net.rs`, `tls.rs`): `WSAPoll` unter Windows, sonst `poll`.

use std::time::Duration;

#[cfg(windows)]
pub(crate) type Raw = std::os::windows::io::RawSocket;
#[cfg(unix)]
pub(crate) type Raw = std::os::fd::RawFd;

#[cfg(windows)]
pub(crate) fn raw(s: &impl std::os::windows::io::AsRawSocket) -> Raw {
    s.as_raw_socket()
}
#[cfg(unix)]
pub(crate) fn raw(s: &impl std::os::fd::AsRawFd) -> Raw {
    s.as_raw_fd()
}

/// Wartet höchstens `limit`, bis einer der Sockets bereit ist (`true`: zum Schreiben, sonst zum
/// Lesen). Auch ein Fehler gilt als bereit: Der nächste Aufruf auf dem Socket nennt ihn.
pub(crate) fn wait(socks: &[(Raw, bool)], limit: Duration) -> bool {
    let ms = limit.as_micros().div_ceil(1000).min(i32::MAX as u128) as i32;
    let mut fds: Vec<sys::PollFd> = socks.iter().map(|(s, write)| sys::PollFd { fd: *s as _, events: if *write { sys::OUT } else { sys::IN }, revents: 0 }).collect();
    unsafe { sys::poll(fds.as_mut_ptr(), fds.len() as _, ms) != 0 }
}

#[cfg(windows)]
mod sys {
    #[repr(C)]
    pub(super) struct PollFd {
        pub fd: usize,
        pub events: i16,
        pub revents: i16,
    }
    pub(super) const IN: i16 = 0x0100; // POLLRDNORM
    pub(super) const OUT: i16 = 0x0010; // POLLWRNORM

    #[link(name = "ws2_32")]
    unsafe extern "system" {
        #[link_name = "WSAPoll"]
        pub(super) fn poll(fds: *mut PollFd, n: u32, timeout: i32) -> i32;
    }
}

#[cfg(unix)]
mod sys {
    #[repr(C)]
    pub(super) struct PollFd {
        pub fd: i32,
        pub events: i16,
        pub revents: i16,
    }
    pub(super) const IN: i16 = 0x0001; // POLLIN
    pub(super) const OUT: i16 = 0x0004; // POLLOUT

    #[cfg(target_os = "macos")]
    type Count = u32;
    #[cfg(not(target_os = "macos"))]
    type Count = std::ffi::c_ulong;

    unsafe extern "C" {
        pub(super) fn poll(fds: *mut PollFd, n: Count, timeout: i32) -> i32;
    }
}
