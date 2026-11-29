/**
 * VoiceBilling.jsx
 * ================
 * Full voice-driven billing panel.
 *
 * How it works:
 *  1. User clicks "Start Listening" → browser asks for mic permission.
 *  2. User says a phrase like:
 *       "add 2 sugar"       →  add 2 units of a product matching "sugar"
 *       "remove rice"       →  remove rice from cart
 *       "clear cart"        →  empty the cart
 *       "checkout"          →  submit the bill
 *  3. Each recognised phrase is parsed by parseVoiceCommand().
 *  4. The result card shows what was understood + what action was taken.
 *
 * Supported voice commands (case-insensitive, in English/Hinglish):
 *   add [qty] <product>     e.g. "add 3 biscuit"
 *   remove <product>        e.g. "remove biscuit"
 *   clear cart / clear all
 *   checkout / done / pay
 *   cancel                  → stop listening
 */

import { useCallback, useState } from 'react';
import {
  Mic, MicOff, Volume2, AlertCircle, CheckCircle,
  Info, Trash2, ShoppingCart, Loader,
} from 'lucide-react';
import useSpeechRecognition from '../hooks/useSpeechRecognition';
import { useCart } from '../context/CartContext';

// ── Command parser ──────────────────────────────────────────────────────────
/**
 * Fuzzy match a spoken word against a product name.
 * Returns true if every word in `query` appears (as substring) in `name`.
 */
function fuzzyMatch(query, name) {
  const q = query.toLowerCase().trim();
  const n = name.toLowerCase();
  if (!q) return false;
  return q.split(/\s+/).every((word) => n.includes(word));
}

/**
 * Parse a raw transcript into an action object.
 *
 * Returns:
 *   { action: 'add'|'remove'|'clear'|'checkout'|'unknown',
 *     qty?: number, query?: string, raw: string }
 */
export function parseVoiceCommand(text) {
  const raw = text.trim();
  const lower = raw.toLowerCase();

  // clear cart / clear all
  if (/\b(clear|empty|reset)\b.*(cart|bill|all)?\b/.test(lower) ||
      lower === 'clear') {
    return { action: 'clear', raw };
  }

  // checkout / done / pay / bill karo / confirm
  if (/\b(checkout|done|pay|confirm|finalize|bill karo|complete)\b/.test(lower)) {
    return { action: 'checkout', raw };
  }

  // cancel / stop / ruko
  if (/\b(cancel|stop listening|ruko)\b/.test(lower)) {
    return { action: 'cancel', raw };
  }

  // remove / nikalo / hatao <product>
  const removeMatch = lower.match(
    /\b(?:remove|delete|nikalo|hatao|cancel)\s+(.+)/
  );
  if (removeMatch) {
    return { action: 'remove', query: removeMatch[1].trim(), raw };
  }

  // add [qty] <product>  — "add 2 sugar" or "add sugar" or "2 sugar"
  const addMatch = lower.match(
    /(?:\badd\b\s+)?(\d+)\s+(.+)|(?:\badd\b\s+)(.+)/
  );
  if (addMatch) {
    if (addMatch[1] && addMatch[2]) {
      return { action: 'add', qty: parseInt(addMatch[1], 10), query: addMatch[2].trim(), raw };
    }
    if (addMatch[3]) {
      return { action: 'add', qty: 1, query: addMatch[3].trim(), raw };
    }
  }

  return { action: 'unknown', raw };
}

// ── Component ───────────────────────────────────────────────────────────────
export default function VoiceBilling({ products = [], onCheckout }) {
  const { cartItems, addToCart, removeItem, clearCart } = useCart();

  const [log, setLog] = useState([]);    // command history shown to user
  const [lang, setLang] = useState('en-IN');

  const appendLog = (entry) =>
    setLog((prev) => [entry, ...prev].slice(0, 20)); // keep last 20

  // ── Voice command processor ──────────────────────────────────────────────
  const handleResult = useCallback((finalText) => {
    const cmd = parseVoiceCommand(finalText);

    switch (cmd.action) {
      case 'add': {
        const matches = products.filter((p) => fuzzyMatch(cmd.query, p.name));
        if (matches.length === 0) {
          appendLog({
            type: 'error',
            msg: `❌ No product found matching "${cmd.query}"`,
            raw: cmd.raw,
          });
        } else {
          const product = matches[0];
          const qty = cmd.qty || 1;
          if (product.quantity < qty) {
            appendLog({
              type: 'error',
              msg: `❌ Only ${product.quantity} units of "${product.name}" in stock`,
              raw: cmd.raw,
            });
          } else {
            for (let i = 0; i < qty; i++) addToCart(product);
            appendLog({
              type: 'success',
              msg: `✅ Added ${qty}× ${product.name} (₹${(product.price * qty).toFixed(2)})`,
              raw: cmd.raw,
            });
          }
        }
        break;
      }

      case 'remove': {
        const inCart = cartItems.find((i) =>
          fuzzyMatch(cmd.query, i.name)
        );
        if (!inCart) {
          appendLog({
            type: 'error',
            msg: `❌ "${cmd.query}" is not in the cart`,
            raw: cmd.raw,
          });
        } else {
          removeItem(inCart.id);
          appendLog({ type: 'success', msg: `🗑 Removed ${inCart.name}`, raw: cmd.raw });
        }
        break;
      }

      case 'clear': {
        clearCart();
        appendLog({ type: 'info', msg: '🧹 Cart cleared', raw: cmd.raw });
        break;
      }

      case 'checkout': {
        appendLog({ type: 'info', msg: '🛒 Initiating checkout…', raw: cmd.raw });
        onCheckout?.();
        break;
      }

      case 'cancel': {
        stop();
        appendLog({ type: 'info', msg: '🛑 Listening stopped', raw: cmd.raw });
        break;
      }

      default: {
        appendLog({
          type: 'warn',
          msg: `🤔 Didn't understand: "${cmd.raw}"`,
          raw: cmd.raw,
        });
      }
    }
  }, [products, cartItems, addToCart, removeItem, clearCart, onCheckout]);

  const { supported, listening, interimText, error, start, stop, reset } =
    useSpeechRecognition({ onResult: handleResult, lang });

  const toggle = () => {
    if (listening) { stop(); }
    else           { reset(); start(); }
  };

  if (!supported) {
    return (
      <div className="voice-unsupported">
        <AlertCircle size={20} />
        <div>
          <strong>Voice billing not supported</strong>
          <p>Please use Chrome or Edge for voice features.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="voice-billing-panel">

      {/* ── Header ── */}
      <div className="vb-header">
        <div className="vb-title">
          <Mic size={18} />
          <span>Voice Billing</span>
          {listening && <span className="vb-live-badge">LIVE</span>}
        </div>

        <div className="vb-controls">
          <select
            className="lang-select"
            value={lang}
            onChange={(e) => setLang(e.target.value)}
            disabled={listening}
            title="Recognition language"
          >
            <option value="en-IN">English (India)</option>
            <option value="hi-IN">Hindi</option>
            <option value="en-US">English (US)</option>
          </select>

          <button
            className={`vb-toggle-btn ${listening ? 'active' : ''}`}
            onClick={toggle}
          >
            {listening
              ? <><MicOff size={15} /> Stop</>
              : <><Mic size={15} /> Start Listening</>}
          </button>
        </div>
      </div>

      {/* ── Live visualiser ── */}
      {listening && (
        <div className="vb-live-bar">
          <div className="vb-pulse-ring" />
          <span className="vb-interim">
            {interimText || 'Listening… say a command'}
          </span>
        </div>
      )}

      {/* ── Error banner ── */}
      {error && (
        <div className="vb-error">
          <AlertCircle size={14} /> {error}
        </div>
      )}

      {/* ── Command cheat-sheet ── */}
      <div className="vb-cheatsheet">
        <Volume2 size={13} />
        <span>
          Say: <em>"add 2 sugar"</em> · <em>"remove rice"</em> ·{' '}
          <em>"clear cart"</em> · <em>"checkout"</em>
        </span>
      </div>

      {/* ── Log ── */}
      {log.length > 0 && (
        <div className="vb-log">
          {log.map((entry, i) => (
            <div key={i} className={`vb-log-entry ${entry.type}`}>
              <span className="vb-log-msg">{entry.msg}</span>
              <span className="vb-log-raw">"{entry.raw}"</span>
            </div>
          ))}
        </div>
      )}

      {/* ── Empty state ── */}
      {!listening && log.length === 0 && (
        <div className="vb-idle">
          <ShoppingCart size={32} />
          <p>Click <strong>Start Listening</strong> and speak product names to add them to the bill.</p>
        </div>
      )}
    </div>
  );
}
