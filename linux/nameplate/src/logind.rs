use glib::{Variant, variant::ObjectPath};
use gtk::{gio, glib};

const LOGIN1: &str = "org.freedesktop.login1";
const NO_SESSION: &str = "org.freedesktop.login1.NoSessionForPID";

pub fn session_path(connection: &gio::DBusConnection) -> Option<ObjectPath> {
    let call = |path: &str, interface: &str, method: &str, parameters: Variant| {
        connection.call_sync(
            Some(LOGIN1),
            path,
            interface,
            method,
            Some(&parameters),
            None,
            gio::DBusCallFlags::NONE,
            1000,
            gio::Cancellable::NONE,
        )
    };
    let session = call(
        "/org/freedesktop/login1",
        "org.freedesktop.login1.Manager",
        "GetSessionByPID",
        (std::process::id(),).into(),
    );
    resolve(session, |path, interface, property| {
        let reply = call(
            path,
            "org.freedesktop.DBus.Properties",
            "Get",
            (interface, property).into(),
        )
        .ok()?;
        Some(reply.get::<(Variant,)>()?.0)
    })
}

fn concrete(path: ObjectPath) -> Option<ObjectPath> {
    let id = path.strip_prefix("/org/freedesktop/login1/session/")?;
    if matches!(id, "" | "auto" | "self") || id.contains('/') {
        return None;
    }
    Some(path)
}

fn resolve(
    session: Result<Variant, glib::Error>,
    property: impl Fn(&str, &str, &str) -> Option<Variant>,
) -> Option<ObjectPath> {
    match session {
        Ok(reply) => return concrete(reply.get::<(ObjectPath,)>()?.0),
        Err(error) if gio::DBusError::remote_error(&error).as_deref() == Some(NO_SESSION) => {}
        Err(_) => return None,
    }

    // User services have no session scope. Only logind may choose the user's display.
    let display = property(
        "/org/freedesktop/login1/user/self",
        "org.freedesktop.login1.User",
        "Display",
    )?;
    let (id, path) = display.get::<(String, ObjectPath)>()?;
    let path = concrete(path)?;
    let kind = property(&path, "org.freedesktop.login1.Session", "Type")?;
    if id.is_empty() || !matches!(kind.str()?, "x11" | "wayland" | "mir") {
        return None;
    }
    Some(path)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn object(path: &str) -> ObjectPath {
        ObjectPath::try_from(path).unwrap()
    }

    #[test]
    fn pid_session_takes_precedence_and_aliases_never_match() {
        for id in ["c1", "self", "auto", "c1/child"] {
            let path = object(&format!("/org/freedesktop/login1/session/{id}"));
            let reply = (path.clone(),).into();
            let result = resolve(Ok(reply), |_, _, _| panic!("unexpected fallback"));
            assert_eq!(result, (id == "c1").then_some(path));
        }
        let denied =
            gio::DBusError::new_for_dbus_error("org.freedesktop.DBus.Error.AccessDenied", "denied");
        assert_eq!(
            resolve(Err(denied), |_, _, _| panic!("unexpected fallback")),
            None
        );
    }

    #[test]
    fn user_service_requires_its_own_graphical_display() {
        let session = "/org/freedesktop/login1/session/_32";
        for (id, path, kind, expected) in [
            ("2", session, "wayland", true),
            ("2", session, "x11", true),
            ("2", session, "tty", false),
            ("", "/", "", false),
            ("2", "/org/freedesktop/login1/session/auto", "x11", false),
        ] {
            let no_session = gio::DBusError::new_for_dbus_error(NO_SESSION, "no session");
            let result = resolve(Err(no_session), |target, interface, property| {
                match (target, interface, property) {
                    (
                        "/org/freedesktop/login1/user/self",
                        "org.freedesktop.login1.User",
                        "Display",
                    ) => Some((id, object(path)).into()),
                    (p, "org.freedesktop.login1.Session", "Type") if p == session => {
                        Some(kind.into())
                    }
                    _ => panic!("unexpected lookup"),
                }
            });
            assert_eq!(result, expected.then(|| object(session)));
        }
    }
}
