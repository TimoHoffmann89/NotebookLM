import { describe, expect, it } from 'vitest';
import { validatePassword, validateUsername } from './validation';

describe('validateUsername', () => {
  it.each(['abc', 'Alice_1', 'a.b-c', 'x'.repeat(32)])('accepts %s', (name) => {
    expect(validateUsername(name)).toBeNull();
  });

  it.each(['ab', 'x'.repeat(33), 'has space', 'ümlaut', ''])('rejects "%s"', (name) => {
    expect(validateUsername(name)).not.toBeNull();
  });
});

describe('validatePassword', () => {
  it('enforces 10 to 128 characters', () => {
    expect(validatePassword('x'.repeat(9))).not.toBeNull();
    expect(validatePassword('x'.repeat(10))).toBeNull();
    expect(validatePassword('x'.repeat(128))).toBeNull();
    expect(validatePassword('x'.repeat(129))).not.toBeNull();
  });
});
