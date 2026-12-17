const USERNAME_PATTERN = /^[A-Za-z0-9_.-]+$/;

export function validateUsername(username: string): string | null {
  if (username.length < 3 || username.length > 32) {
    return 'Der Benutzername muss 3 bis 32 Zeichen lang sein.';
  }
  if (!USERNAME_PATTERN.test(username)) {
    return 'Erlaubt sind Buchstaben (ohne Umlaute), Ziffern sowie _ . -';
  }
  return null;
}

export function validatePassword(password: string): string | null {
  if (password.length < 10 || password.length > 128) {
    return 'Das Passwort muss 10 bis 128 Zeichen lang sein.';
  }
  return null;
}
