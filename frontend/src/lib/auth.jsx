// SPDX-License-Identifier: AGPL-3.0-or-later
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  api,
  clearSession,
  login as loginRequest,
  logout as logoutRequest,
  onSessionExpired,
  refreshSession,
} from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState("loading");

  useEffect(() => {
    let active = true;
    onSessionExpired(() => {
      setUser(null);
      setStatus("anonymous");
    });

    refreshSession().then((session) => {
      if (!active) return;
      if (session?.user) {
        setUser(session.user);
        setStatus("authenticated");
      } else {
        setUser(null);
        setStatus("anonymous");
      }
    });

    return () => {
      active = false;
      onSessionExpired(null);
    };
  }, []);

  const signIn = useCallback(async (structureCode, username, password) => {
    const session = await loginRequest(structureCode, username, password);
    setUser(session.user);
    setStatus("authenticated");
    return session.user;
  }, []);

  const signOut = useCallback(async () => {
    try {
      await logoutRequest();
    } finally {
      clearSession();
      setUser(null);
      setStatus("anonymous");
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const profile = await api.get("/auth/me");
    setUser(profile);
    return profile;
  }, []);

  const value = useMemo(
    () => ({
      user,
      status,
      signIn,
      signOut,
      refreshUser,
      can: (permission) => Boolean(user?.permissions?.includes(permission)),
    }),
    [user, status, signIn, signOut, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth deve essere usato dentro AuthProvider");
  }
  return context;
}
