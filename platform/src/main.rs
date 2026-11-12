//! Small typed D-Bus service. All unsafe calls are isolated in the libdbus bridge.
mod model;
use model::{Error, State};
use std::{
    ffi::{c_char, c_int, c_long, c_void, CStr},
    fs::File,
    io::Read,
    ptr,
};

mod ffi {
    use super::*;
    pub enum Connection {}
    pub enum Message {}
    #[link(name = "dbus-1")]
    extern "C" {
        pub fn dbus_bus_get_private(kind: c_int, error: *mut c_void) -> *mut Connection;
        pub fn dbus_bus_request_name(
            c: *mut Connection,
            name: *const c_char,
            flags: u32,
            error: *mut c_void,
        ) -> c_int;
        pub fn dbus_connection_set_exit_on_disconnect(c: *mut Connection, exit: c_int);
        pub fn dbus_connection_set_max_message_size(c: *mut Connection, size: c_long);
        pub fn dbus_connection_set_max_received_size(c: *mut Connection, size: c_long);
        pub fn dbus_connection_read_write(c: *mut Connection, timeout: c_int) -> c_int;
        pub fn dbus_connection_pop_message(c: *mut Connection) -> *mut Message;
        pub fn dbus_connection_send(c: *mut Connection, m: *mut Message, serial: *mut u32)
            -> c_int;
        pub fn dbus_connection_close(c: *mut Connection);
        pub fn dbus_connection_unref(c: *mut Connection);
        pub fn dbus_message_get_type(m: *mut Message) -> c_int;
        pub fn dbus_message_get_path(m: *mut Message) -> *const c_char;
        pub fn dbus_message_get_interface(m: *mut Message) -> *const c_char;
        pub fn dbus_message_get_member(m: *mut Message) -> *const c_char;
        pub fn dbus_message_get_signature(m: *mut Message) -> *const c_char;
        pub fn dbus_message_new_method_return(m: *mut Message) -> *mut Message;
        pub fn dbus_message_new_error(
            m: *mut Message,
            name: *const c_char,
            text: *const c_char,
        ) -> *mut Message;
        pub fn dbus_message_get_args(
            m: *mut Message,
            error: *mut c_void,
            first: c_int,
            ...
        ) -> c_int;
        pub fn dbus_message_append_args(m: *mut Message, first: c_int, ...) -> c_int;
        pub fn dbus_message_unref(m: *mut Message);
    }
}
struct Connection(*mut ffi::Connection);
impl Drop for Connection {
    fn drop(&mut self) {
        unsafe {
            ffi::dbus_connection_close(self.0);
            ffi::dbus_connection_unref(self.0);
        }
    }
}
struct Message(*mut ffi::Message);
impl Message {
    fn new(p: *mut ffi::Message) -> Result<Self, String> {
        if p.is_null() {
            Err("D-Bus message allocation failed".into())
        } else {
            Ok(Self(p))
        }
    }
}
impl Drop for Message {
    fn drop(&mut self) {
        unsafe {
            ffi::dbus_message_unref(self.0);
        }
    }
}

// Borrowed strings are used only while the owning Message is alive. libdbus
// supplies NUL termination and validates message headers before exposing them.
unsafe fn matches(p: *const c_char, expected: &[u8]) -> bool {
    !p.is_null() && CStr::from_ptr(p).to_bytes() == expected
}
fn error(m: &Message, name: &CStr) -> Result<Message, String> {
    Message::new(unsafe {
        ffi::dbus_message_new_error(m.0, name.as_ptr(), c"Request rejected".as_ptr())
    })
}
fn reply_state(m: &Message, state: State) -> Result<Message, String> {
    let reply = Message::new(unsafe { ffi::dbus_message_new_method_return(m.0) })?;
    let value = c_int::from(state.reduced_motion);
    // 't', 'u', 'b' take pointers to u64, u32 and dbus_bool_t (C int).
    if unsafe {
        ffi::dbus_message_append_args(
            reply.0,
            116,
            &state.epoch,
            117,
            &state.revision,
            98,
            &value,
            0,
        )
    } == 0
    {
        return Err("D-Bus append failed".into());
    }
    Ok(reply)
}
fn handle(m: &Message, state: &mut State) -> Result<Message, String> {
    unsafe {
        if !matches(ffi::dbus_message_get_path(m.0), b"/org/zunoos/Platform1") {
            return error(m, c"org.freedesktop.DBus.Error.UnknownObject");
        }
        let interface = ffi::dbus_message_get_interface(m.0);
        let method = ffi::dbus_message_get_member(m.0);
        let signature = ffi::dbus_message_get_signature(m.0);
        if matches(interface, b"org.freedesktop.DBus.Introspectable")
            && matches(method, b"Introspect")
        {
            if !matches(signature, b"") {
                return error(m, c"org.freedesktop.DBus.Error.InvalidArgs");
            }
            let reply = Message::new(ffi::dbus_message_new_method_return(m.0))?;
            let xml = concat!(include_str!("../org.zunoos.Platform1.xml"), "\0");
            let p = xml.as_ptr().cast::<c_char>();
            if ffi::dbus_message_append_args(reply.0, 115, &p, 0) == 0 {
                return Err("Introspection append failed".into());
            }
            return Ok(reply);
        }
        if !matches(interface, b"org.zunoos.Platform1") {
            return error(m, c"org.freedesktop.DBus.Error.UnknownInterface");
        }
        if matches(method, b"Ping") {
            if !matches(signature, b"") {
                return error(m, c"org.freedesktop.DBus.Error.InvalidArgs");
            }
            let reply = Message::new(ffi::dbus_message_new_method_return(m.0))?;
            let version = 1u32;
            if ffi::dbus_message_append_args(reply.0, 117, &version, 0) == 0 {
                return Err("Ping append failed".into());
            }
            Ok(reply)
        } else if matches(method, b"GetState") {
            if !matches(signature, b"") {
                return error(m, c"org.freedesktop.DBus.Error.InvalidArgs");
            }
            reply_state(m, *state)
        } else if matches(method, b"SetReducedMotion") {
            if !matches(signature, b"btu") {
                return error(m, c"org.freedesktop.DBus.Error.InvalidArgs");
            }
            let mut value = 0 as c_int;
            let mut epoch = 0u64;
            let mut revision = 0u32;
            if ffi::dbus_message_get_args(
                m.0,
                ptr::null_mut(),
                98,
                &mut value,
                116,
                &mut epoch,
                117,
                &mut revision,
                0,
            ) == 0
            {
                return error(m, c"org.freedesktop.DBus.Error.InvalidArgs");
            }
            match state.set(value != 0, epoch, revision) {
                Ok(()) => reply_state(m, *state),
                Err(Error::StaleInstance) => error(m, c"org.zunoos.Platform1.Error.StaleInstance"),
                Err(Error::Conflict) => error(m, c"org.zunoos.Platform1.Error.Conflict"),
                Err(Error::RevisionExhausted) => {
                    error(m, c"org.zunoos.Platform1.Error.RevisionExhausted")
                }
            }
        } else {
            error(m, c"org.freedesktop.DBus.Error.UnknownMethod")
        }
    }
}
fn run() -> Result<(), String> {
    let mut bytes = [0u8; 8];
    File::open("/dev/urandom")
        .and_then(|mut f| f.read_exact(&mut bytes))
        .map_err(|e| e.to_string())?;
    let epoch = u64::from_ne_bytes(bytes);
    if epoch == 0 {
        return Err("Zero instance identifier".into());
    }
    let mut state = State::new(epoch);
    let raw = unsafe { ffi::dbus_bus_get_private(1, ptr::null_mut()) };
    if raw.is_null() {
        return Err("System bus connection failed".into());
    }
    let connection = Connection(raw);
    unsafe {
        ffi::dbus_connection_set_exit_on_disconnect(raw, 0);
        ffi::dbus_connection_set_max_message_size(raw, 4096);
        ffi::dbus_connection_set_max_received_size(raw, 16384);
        if ffi::dbus_bus_request_name(raw, c"org.zunoos.Platform1".as_ptr(), 4, ptr::null_mut())
            != 1
        {
            return Err("Exclusive service name denied or already owned".into());
        }
    }
    println!("ZUNO_M4_SERVICE_READY epoch={epoch}");
    loop {
        let next = unsafe { ffi::dbus_connection_pop_message(connection.0) };
        if next.is_null() {
            if unsafe { ffi::dbus_connection_read_write(connection.0, -1) } == 0 {
                return Err("System bus disconnected".into());
            }
            continue;
        }
        let message = Message(next);
        if unsafe { ffi::dbus_message_get_type(message.0) } != 1 {
            continue;
        }
        let reply = handle(&message, &mut state)?;
        if unsafe { ffi::dbus_connection_send(connection.0, reply.0, ptr::null_mut()) } == 0 {
            return Err("D-Bus send failed".into());
        }
        // Nonblocking I/O flushes queued replies; the next read sleeps indefinitely.
        if unsafe { ffi::dbus_connection_read_write(connection.0, 0) } == 0 {
            return Err("System bus disconnected".into());
        }
    }
}
fn main() {
    if let Err(e) = run() {
        eprintln!("ZUNO_M4_SERVICE_ERROR {e}");
        std::process::exit(1);
    }
}
