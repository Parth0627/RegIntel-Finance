import React, { useEffect, useRef } from 'react';

const LENGTH = 6;

/**
 * Six one-digit boxes for an emailed code.
 *
 * Typing advances to the next box, Backspace clears and moves back, arrow keys and Home/End move,
 * pasting a whole code fills every box, and onComplete fires when the sixth digit is entered.
 * The first box carries autocomplete="one-time-code" so phones can offer the code.
 */
export const CodeInput: React.FC<{
  value: string;
  onChange: (value: string) => void;
  onComplete?: (code: string) => void;
  disabled?: boolean;
  invalid?: boolean;
  autoFocus?: boolean;
  label?: string;
}> = ({ value, onChange, onComplete, disabled, invalid, autoFocus = true, label = 'Verification code' }) => {
  const refs = useRef<Array<HTMLInputElement | null>>([]);
  const digits = Array.from({ length: LENGTH }, (_, i) => value[i] || '');

  useEffect(() => {
    if (autoFocus) refs.current[0]?.focus();
  }, [autoFocus]);

  const focus = (i: number) => {
    const el = refs.current[Math.max(0, Math.min(LENGTH - 1, i))];
    el?.focus();
    el?.select();
  };

  const commit = (next: string) => {
    const clean = next.replace(/\D/g, '').slice(0, LENGTH);
    onChange(clean);
    if (clean.length === LENGTH) onComplete?.(clean);
  };

  const setDigitAt = (i: number, digit: string) => {
    const arr = digits.slice();
    arr[i] = digit;
    // keep the code contiguous: everything after an empty box is dropped
    const firstGap = arr.findIndex((d) => d === '');
    const joined = (firstGap === -1 ? arr : arr.slice(0, firstGap)).join('');
    commit(joined);
  };

  const handleChange = (i: number, raw: string) => {
    const typed = raw.replace(/\D/g, '');
    if (!typed) return;
    if (typed.length > 1) {
      // Autofill or a fast paste into one box: spread from the start
      commit((digits.slice(0, i).join('') + typed).slice(0, LENGTH));
      focus(Math.min(i + typed.length, LENGTH - 1));
      return;
    }
    setDigitAt(i, typed);
    if (i < LENGTH - 1) focus(i + 1);
  };

  const handleKeyDown = (i: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace') {
      e.preventDefault();
      if (digits[i]) {
        commit(digits.slice(0, i).join(''));
      } else if (i > 0) {
        commit(digits.slice(0, i - 1).join(''));
        focus(i - 1);
      }
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      focus(i - 1);
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      focus(i + 1);
    } else if (e.key === 'Home') {
      e.preventDefault();
      focus(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      focus(LENGTH - 1);
    }
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '');
    if (!pasted) return;
    e.preventDefault();
    commit(pasted);
    focus(Math.min(pasted.length, LENGTH - 1));
  };

  return (
    <fieldset className="space-y-2" disabled={disabled}>
      <legend className="text-sm font-medium text-text mb-2">{label}</legend>
      <div className="flex gap-2 justify-between" data-testid="code-input">
        {digits.map((d, i) => (
          <input
            key={i}
            ref={(el) => (refs.current[i] = el)}
            type="text"
            inputMode="numeric"
            pattern="[0-9]*"
            maxLength={LENGTH}
            autoComplete={i === 0 ? 'one-time-code' : 'off'}
            aria-label={`Digit ${i + 1} of ${LENGTH}`}
            aria-invalid={invalid || undefined}
            value={d}
            onChange={(e) => handleChange(i, e.target.value)}
            onKeyDown={(e) => handleKeyDown(i, e)}
            onPaste={handlePaste}
            onFocus={(e) => e.target.select()}
            className={`w-12 h-14 rounded-control border text-center text-2xl font-semibold tabular-nums bg-surface-raised text-text focus:outline-none focus:border-primary ${
              invalid ? 'border-danger' : 'border-border'
            }`}
            data-testid={`code-digit-${i}`}
          />
        ))}
      </div>
    </fieldset>
  );
};
