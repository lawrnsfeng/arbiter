import { escapeHtml } from "./html.ts";

export interface Signup {
  email: string;
  password: string;
  newsletter: boolean;
}

/** The signup page form; `error` is shown above the fields after a failed attempt. */
export function renderSignup(error?: string): string {
  const alert = error ? `<p class="error" role="alert">${escapeHtml(error)}</p>` : "";
  return `<form id="signup" method="post" action="/signup" data-testid="signup-form">
  ${alert}
  <label>Email <input name="email" type="email" required autocomplete="email"></label>
  <label>Password <input name="password" type="password" required minlength="12"></label>
  <label><input name="newsletter" type="checkbox" value="yes"> Send me product news</label>
  <p>By signing up you accept the <a href="/terms">terms</a> and the <a href="/privacy">privacy policy</a>.</p>
  <button type="submit" data-testid="signup-submit">Create account</button>
  <a href="/login">I already have an account</a>
</form>`;
}

export function parseSignup(body: URLSearchParams): Signup {
  return {
    email: (body.get("email") ?? "").trim().toLowerCase(),
    password: body.get("password") ?? "",
    newsletter: body.get("newsletter") === "yes",
  };
}
