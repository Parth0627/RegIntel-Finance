import React, { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { CodeInput } from '../components/auth/CodeInput';
import { PasswordPolicy, policyChecks, strengthScore } from '../components/auth/PasswordPolicy';
import { maskEmail } from '../components/auth/AuthLayout';
import { safeReturnTo } from '../auth/handoff';

afterEach(cleanup);

const Harness: React.FC<{ onComplete?: (c: string) => void }> = ({ onComplete }) => {
  const [value, setValue] = useState('');
  return <CodeInput value={value} onChange={setValue} onComplete={onComplete} />;
};

const digit = (i: number) => screen.getByTestId(`code-digit-${i}`) as HTMLInputElement;

describe('CodeInput', () => {
  it('has six labelled boxes and one-time-code autofill on the first', () => {
    render(<Harness />);
    expect(screen.getByRole('group', { name: 'Verification code' })).toBeTruthy();
    for (let i = 0; i < 6; i++) expect(screen.getByLabelText(`Digit ${i + 1} of 6`)).toBeTruthy();
    expect(digit(0).getAttribute('autocomplete')).toBe('one-time-code');
    expect(digit(0).getAttribute('inputmode')).toBe('numeric');
  });

  it('moves focus forward while typing and submits on the sixth digit', () => {
    const done = vi.fn();
    render(<Harness onComplete={done} />);
    '12345'.split('').forEach((d, i) => fireEvent.change(digit(i), { target: { value: d } }));
    expect(document.activeElement).toBe(digit(5));
    expect(done).not.toHaveBeenCalled();
    fireEvent.change(digit(5), { target: { value: '6' } });
    expect(done).toHaveBeenCalledWith('123456');
  });

  it('ignores letters', () => {
    render(<Harness />);
    fireEvent.change(digit(0), { target: { value: 'a' } });
    expect(digit(0).value).toBe('');
  });

  it('fills every box from a paste and keeps only digits', () => {
    const done = vi.fn();
    render(<Harness onComplete={done} />);
    fireEvent.paste(digit(0), { clipboardData: { getData: () => ' 987-654 ' } });
    expect([0, 1, 2, 3, 4, 5].map((i) => digit(i).value).join('')).toBe('987654');
    expect(done).toHaveBeenCalledWith('987654');
  });

  it('backspace on an empty box clears the previous one and moves back', () => {
    render(<Harness />);
    fireEvent.change(digit(0), { target: { value: '4' } });
    fireEvent.change(digit(1), { target: { value: '2' } });
    fireEvent.keyDown(digit(2), { key: 'Backspace' });
    expect(digit(1).value).toBe('');
    expect(document.activeElement).toBe(digit(1));
  });

  it('arrow keys move between boxes', () => {
    render(<Harness />);
    digit(2).focus();
    fireEvent.keyDown(digit(2), { key: 'ArrowLeft' });
    expect(document.activeElement).toBe(digit(1));
    fireEvent.keyDown(digit(1), { key: 'ArrowRight' });
    expect(document.activeElement).toBe(digit(2));
  });
});

describe('password policy', () => {
  it('needs 10 characters, at most 72 bytes, and no email name', () => {
    expect(policyChecks('short', 'a@b.c').every((c) => c.ok)).toBe(false);
    expect(policyChecks('long enough pass', 'someone@example.com').every((c) => c.ok)).toBe(true);
    expect(policyChecks('someone-was-here-1', 'someone@example.com').every((c) => c.ok)).toBe(false);
    expect(policyChecks('é'.repeat(40), '').every((c) => c.ok)).toBe(false); // 80 bytes
  });

  it('gives a rough strength hint', () => {
    expect(strengthScore('')).toBe(0);
    expect(strengthScore('aaaaaaaaaa')).toBe(1);
    expect(strengthScore('Correct-Horse-9')).toBe(4);
  });

  it('renders each rule', () => {
    render(<PasswordPolicy password="abc" email="x@y.z" />);
    expect(screen.getByTestId('password-policy').textContent).toContain('At least 10 characters');
  });
});

describe('helpers', () => {
  it('masks an email address', () => {
    const masked = maskEmail('reader@example.com');
    expect(masked).not.toContain('reader');
    expect(masked.endsWith('@example.com')).toBe(true);
  });

  it('only accepts same-site returnTo paths', () => {
    expect(safeReturnTo('?returnTo=%2Fportfolio')).toBe('/portfolio');
    expect(safeReturnTo('?returnTo=https%3A%2F%2Fevil.test')).toBeNull();
    expect(safeReturnTo('?returnTo=%2F%2Fevil.test')).toBeNull();
    expect(safeReturnTo('')).toBeNull();
  });
});
