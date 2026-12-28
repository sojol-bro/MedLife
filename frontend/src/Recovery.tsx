import { useState } from "react";
import { api, Home } from "./api";
export default function Recovery({
  home,
  nav,
}: {
  home: Home;
  nav: (s: string) => void;
}) {
  const [message, set] = useState(""),
    [busy, wait] = useState(false),
    [done, finish] = useState(false);
  const q = new URLSearchParams(location.search);
  const uid = q.get("uid"),
    token = q.get("token");
  return (
    <main className="authPage">
      <div className="wrap">
        <form
          className="authCard"
          onSubmit={async (e) => {
            e.preventDefault();
            wait(true);
            try {
              await api("reset/", home.csrf, {
                ...Object.fromEntries(new FormData(e.currentTarget)),
                uid,
                token,
              });
              finish(true);
              set(
                uid
                  ? "Your password has been updated."
                  : "If the account exists, a reset link has been sent.",
              );
              history.replaceState(null, "", "/#/Reset");
            } catch (e) {
              set((e as Error).message);
            } finally {
              wait(false);
            }
          }}
        >
          <h3>{uid ? "Choose a new password" : "Reset password"}</h3>
          {!done && (
            <>
              {uid ? (
                <label>
                  New password
                  <input
                    type="password"
                    name="password"
                    minLength={8}
                    required
                  />
                </label>
              ) : (
                <label>
                  Account email
                  <input type="email" name="email" required />
                </label>
              )}
              <button disabled={busy} className="btn">
                {uid ? "Save password" : "Send reset link"}
              </button>
            </>
          )}
          <p role="status">{message}</p>
          <button type="button" className="link" onClick={() => nav("Sign in")}>
            Return to sign in
          </button>
        </form>
      </div>
    </main>
  );
}
