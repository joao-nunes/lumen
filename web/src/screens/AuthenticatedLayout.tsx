import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router";
import { errorMessage } from "../api/client";
import { fetchMe, logOut } from "../api/session";
import { CrisisServices } from "../safety/CrisisServices";
import styles from "./AuthenticatedLayout.module.css";

/** Every screen behind login. A missing session sends the user to Log in (see api/session.ts). */
export function AuthenticatedLayout() {
  const me = useQuery({ queryKey: ["me"], queryFn: fetchMe });
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [logOutError, setLogOutError] = useState<string | null>(null);

  // The crisis services show on both screens: they're public and built in, so they need no API
  // (spec 013 Q14), and a session check that hangs must not leave the page without them.
  if (me.isPending) {
    return (
      <>
        <p>Loading…</p>
        <CrisisServices />
      </>
    );
  }
  if (me.isError) {
    return (
      <>
        <p role="alert">Lumen couldn't be reached. Reload the page to try again.</p>
        <CrisisServices />
      </>
    );
  }

  async function handleLogOut() {
    try {
      await logOut();
    } catch (error) {
      setLogOutError(errorMessage(error));
      return;
    }
    queryClient.clear(); // the next user of this browser must not see this user's cached data
    await navigate("/login");
  }

  return (
    <>
      <header className={styles.header}>
        <Link to="/" className={styles.wordmark ?? ""}>
          Lumen
        </Link>
        <nav className={styles.nav}>
          <NavLink to="/">Check-in</NavLink>
          <NavLink to="/overview">Overview</NavLink>
          <NavLink to="/context">Personal context</NavLink>
          <NavLink to="/safety-plan">Safety plan</NavLink>
          <NavLink to="/privacy">Privacy</NavLink>
        </nav>
        <NavLink to="/help" className={styles.help ?? ""}>
          Need help now?
        </NavLink>
        <span className={styles.account}>
          {me.data.email}
          <button type="button" onClick={() => void handleLogOut()}>
            Log out
          </button>
        </span>
      </header>
      {logOutError !== null && <p role="alert">{logOutError}</p>}
      <main>
        <Outlet />
      </main>
    </>
  );
}
