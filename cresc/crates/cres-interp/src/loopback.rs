//! Verbindungsaufbau ohne SYN-Wiederholungen über Loopback (Windows).
//!
//! Windows wertet ein RST auf das SYN nicht sofort als Abweisung, sondern wiederholt das SYN; ein
//! abgewiesener Verbindungsaufbau dauert so etwa 2 s, auch über Loopback (unter "localhost" zuerst
//! ::1, auch wenn der Server nur an 127.0.0.1 lauscht). Auf Loopback geht kein Paket verloren: Dort
//! schaltet `SIO_TCP_INITIAL_RTO` die Wiederholungen ab, die Abweisung kommt sofort und bleibt eine
//! Abweisung. Im übrigen Netz und auf anderen Systemen bleibt es bei `TcpStream::connect`. Die
//! C-Laufzeit von crescc macht dasselbe (`net_loopback_fast` in cres_rt.c).

use std::io;
use std::net::{SocketAddr, TcpStream};
use std::time::Duration;

/// Wie `TcpStream::connect` bzw. `connect_timeout`, über Loopback unter Windows ohne SYN-Wiederholungen
pub(crate) fn connect(addr: SocketAddr, timeout: Option<Duration>) -> io::Result<TcpStream> {
    #[cfg(windows)]
    if addr.ip().is_loopback() || matches!(addr, SocketAddr::V6(a) if a.ip().to_ipv4_mapped().is_some_and(|v| v.is_loopback())) {
        return win::connect(addr, timeout);
    }
    match timeout {
        None => TcpStream::connect(addr),
        Some(t) => TcpStream::connect_timeout(&addr, t),
    }
}

#[cfg(windows)]
mod win {
    use std::ffi::c_void;
    use std::io;
    use std::net::{SocketAddr, TcpStream};
    use std::os::windows::io::FromRawSocket;
    use std::time::Duration;

    type Socket = usize;
    const INVALID_SOCKET: Socket = !0;
    const AF_INET: i32 = 2;
    const AF_INET6: i32 = 23;
    const SOCK_STREAM: i32 = 1;
    const IPPROTO_TCP: i32 = 6;
    const WSA_FLAG_OVERLAPPED: u32 = 0x01;
    const WSA_FLAG_NO_HANDLE_INHERIT: u32 = 0x80;
    /// SIO_TCP_INITIAL_RTO aus mstcpip.h (ab Windows 8)
    const SIO_TCP_INITIAL_RTO: u32 = 0x9800_0011;
    const FIONBIO: i32 = 0x8004_667e_u32 as i32;
    const WSAEWOULDBLOCK: i32 = 10035;
    const SOL_SOCKET: i32 = 0xffff;
    const SO_ERROR: i32 = 0x1007;

    /// TCP_INITIAL_RTO_PARAMETERS
    #[repr(C)]
    struct InitialRto {
        rtt: u16,
        max_syn_retransmissions: u8,
    }

    #[repr(C)]
    struct FdSet {
        count: u32,
        sockets: [Socket; 64],
    }

    #[repr(C)]
    struct TimeVal {
        sec: i32,
        usec: i32,
    }

    #[link(name = "ws2_32")]
    unsafe extern "system" {
        fn WSASocketW(af: i32, ty: i32, proto: i32, info: *mut c_void, group: u32, flags: u32) -> Socket;
        fn WSAIoctl(s: Socket, code: u32, inb: *const c_void, inl: u32, outb: *mut c_void, outl: u32, got: *mut u32, ov: *mut c_void, cr: *mut c_void) -> i32;
        fn ioctlsocket(s: Socket, cmd: i32, arg: *mut u32) -> i32;
        #[link_name = "connect"]
        fn ws_connect(s: Socket, name: *const c_void, len: i32) -> i32;
        fn select(n: i32, r: *mut FdSet, w: *mut FdSet, e: *mut FdSet, t: *const TimeVal) -> i32;
        fn getsockopt(s: Socket, level: i32, name: i32, val: *mut c_void, len: *mut i32) -> i32;
        fn WSAGetLastError() -> i32;
        fn WSAStartup(version: u16, data: *mut c_void) -> i32;
    }

    /// WSADATA (408 Bytes), mit Reserve
    #[repr(C, align(8))]
    struct WsaData([u8; 512]);

    /// Winsock starten: std tut es bei seinem ersten eigenen Socket, und eine Adresse als Text löst
    /// es ohne Winsock auf. Wiederholt schadet es nicht, zurückgenommen wird es nie.
    fn start() {
        static ONCE: std::sync::Once = std::sync::Once::new();
        ONCE.call_once(|| {
            let mut data = WsaData([0; 512]);
            unsafe { WSAStartup(0x0202, &mut data as *mut WsaData as *mut c_void) };
        });
    }

    fn last() -> io::Error {
        io::Error::from_raw_os_error(unsafe { WSAGetLastError() })
    }

    /// sockaddr_in bzw. sockaddr_in6 als Bytes
    fn raw_addr(addr: &SocketAddr) -> Vec<u8> {
        let mut b = Vec::with_capacity(28);
        match addr {
            SocketAddr::V4(a) => {
                b.extend_from_slice(&(AF_INET as u16).to_le_bytes());
                b.extend_from_slice(&a.port().to_be_bytes());
                b.extend_from_slice(&a.ip().octets());
                b.extend_from_slice(&[0; 8]);
            }
            SocketAddr::V6(a) => {
                b.extend_from_slice(&(AF_INET6 as u16).to_le_bytes());
                b.extend_from_slice(&a.port().to_be_bytes());
                b.extend_from_slice(&a.flowinfo().to_be_bytes());
                b.extend_from_slice(&a.ip().octets());
                b.extend_from_slice(&a.scope_id().to_le_bytes());
            }
        }
        b
    }

    pub(super) fn connect(addr: SocketAddr, timeout: Option<Duration>) -> io::Result<TcpStream> {
        start();
        let af = if addr.is_ipv4() { AF_INET } else { AF_INET6 };
        let s = unsafe { WSASocketW(af, SOCK_STREAM, IPPROTO_TCP, std::ptr::null_mut(), 0, WSA_FLAG_OVERLAPPED | WSA_FLAG_NO_HANDLE_INHERIT) };
        if s == INVALID_SOCKET {
            return Err(last());
        }
        // Gehört der Socket erst dem TcpStream, schließt dieser ihn auch im Fehlerfall.
        let stream = unsafe { TcpStream::from_raw_socket(s as u64) };
        let rto = InitialRto { rtt: 0xFFFF, max_syn_retransmissions: 0xFE };
        let mut got = 0u32;
        unsafe {
            WSAIoctl(s, SIO_TCP_INITIAL_RTO, &rto as *const _ as *const c_void, std::mem::size_of::<InitialRto>() as u32, std::ptr::null_mut(), 0, &mut got, std::ptr::null_mut(), std::ptr::null_mut());
        }
        let raw = raw_addr(&addr);
        let Some(t) = timeout else {
            if unsafe { ws_connect(s, raw.as_ptr() as *const c_void, raw.len() as i32) } != 0 {
                return Err(last());
            }
            return Ok(stream);
        };
        let mut on = 1u32;
        if unsafe { ioctlsocket(s, FIONBIO, &mut on) } != 0 {
            return Err(last());
        }
        if unsafe { ws_connect(s, raw.as_ptr() as *const c_void, raw.len() as i32) } != 0 {
            let e = unsafe { WSAGetLastError() };
            if e != WSAEWOULDBLOCK {
                return Err(io::Error::from_raw_os_error(e));
            }
            // Ein gescheiterter Aufbau erscheint unter Windows in der Fehlermenge, ein gelungener in der Schreibmenge.
            let mut w = FdSet { count: 1, sockets: [0; 64] };
            let mut x = FdSet { count: 1, sockets: [0; 64] };
            w.sockets[0] = s;
            x.sockets[0] = s;
            let tv = TimeVal { sec: t.as_secs().min(i32::MAX as u64) as i32, usec: t.subsec_micros() as i32 };
            let n = unsafe { select(0, std::ptr::null_mut(), &mut w, &mut x, &tv) };
            if n < 0 {
                return Err(last());
            }
            if n == 0 {
                return Err(io::Error::new(io::ErrorKind::TimedOut, "connection timed out"));
            }
            let mut err = 0i32;
            let mut len = std::mem::size_of::<i32>() as i32;
            if unsafe { getsockopt(s, SOL_SOCKET, SO_ERROR, &mut err as *mut i32 as *mut c_void, &mut len) } != 0 {
                return Err(last());
            }
            if err != 0 {
                return Err(io::Error::from_raw_os_error(err));
            }
        }
        stream.set_nonblocking(false)?;
        Ok(stream)
    }
}

#[cfg(test)]
mod tests {
    use super::connect;
    use std::io::{Read, Write};
    use std::net::{SocketAddr, TcpListener};
    use std::time::Duration;

    /// Winsock läuft erst, wenn es jemand startet. Meist hat das schon ein Listener oder das Auflösen
    /// eines Namens getan; hier ist der Verbindungsaufbau der erste Netzaufruf des Prozesses. Er steht
    /// deshalb vor jedem anderen, und kein weiterer Test dieses Crates darf vorher das Netz benutzen.
    /// Port 0 nimmt nie eine Verbindung an.
    #[test]
    fn first_network_call_of_the_process() {
        const WSANOTINITIALISED: i32 = 10093;
        for a in ["127.0.0.1:0", "[::1]:0"] {
            let a: SocketAddr = a.parse().unwrap();
            for t in [None, Some(Duration::from_secs(5))] {
                let e = connect(a, t).unwrap_err();
                assert_ne!(e.raw_os_error(), Some(WSANOTINITIALISED), "{a}: {e}");
            }
        }
        let l = TcpListener::bind("127.0.0.1:0").unwrap();
        let a = l.local_addr().unwrap();
        for t in [None, Some(Duration::from_secs(5))] {
            let mut c = connect(a, t).unwrap();
            c.write_all(b"hallo").unwrap();
            drop(c);
            let mut got = String::new();
            l.accept().unwrap().0.read_to_string(&mut got).unwrap();
            assert_eq!(got, "hallo");
        }
    }
}
