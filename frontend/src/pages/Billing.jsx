/**
 * Billing.jsx — Step 7: Enterprise POS Billing Module
 * =====================================================
 * Left pane  : Product browser (search + category chips + product grid)
 * Right pane : Live cart (qty controls, discount, payment, checkout confirm)
 *
 * Features
 * --------
 * ✅ Product search by name / SKU (debounced, real backend)
 * ✅ Category filter chips (dynamic from backend)
 * ✅ Product cards: name, price, stock badge
 * ✅ Add to cart / increment / decrement / remove
 * ✅ Stock guard (can't add more than available)
 * ✅ Discount entry with validation (capped at subtotal)
 * ✅ Subtotal + Grand total (computed from real prices)
 * ✅ Payment method selector: Cash / UPI / Card / Other
 * ✅ Customer name + bill note
 * ✅ Checkout confirmation dialog
 * ✅ Success screen with printable receipt (via ReceiptModal)
 * ✅ Duplicate submission prevention (idempotency_key via crypto.randomUUID)
 * ✅ Voice billing toggle (Step 6 feature preserved)
 */

import { useEffect, useState, useCallback, useRef } from 'react';
import {
  Search, Mic, MicOff, ShoppingBag, Package, X,
  AlertCircle, Trash2, Plus, Minus, CreditCard,
  RefreshCw, CheckCircle, Tag, User, FileText,
  ShoppingCart, ChevronDown, Printer,
} from 'lucide-react';
import { productsApi, salesApi } from '../services/api';
import { useCart } from '../context/CartContext';
import ReceiptModal from '../components/ReceiptModal';
import VoiceBilling from '../components/VoiceBilling';

const PAYMENT_METHODS = [
  { key: 'Cash',  icon: '💵' },
  { key: 'UPI',   icon: '📱' },
  { key: 'Card',  icon: '💳' },
  { key: 'Other', icon: '🔄' },
];

// ── Helpers ─────────────────────────────────────────────────────────────────
const fmt = (n) => `₹${Number(n).toFixed(2)}`;

export default function Billing({ startVoice = false }) {

  // ── Product / search state ─────────────────────────────────────────────────
  const [products,     setProducts]     = useState([]);
  const [categories,   setCategories]   = useState([]);
  const [search,       setSearch]       = useState('');
  const [activeCategory, setActiveCategory] = useState('');
  const [loading,      setLoading]      = useState(false);
  const [fetchError,   setFetchError]   = useState('');

  // ── Checkout state ─────────────────────────────────────────────────────────
  const [customerName,   setCustomerName]   = useState('');
  const [paymentMethod,  setPaymentMethod]  = useState('Cash');
  const [note,           setNote]           = useState('');
  const [checkoutError,  setCheckoutError]  = useState('');
  const [checkingOut,    setCheckingOut]    = useState(false);
  const [showConfirm,    setShowConfirm]    = useState(false);   // confirm dialog
  const [completedSale,  setCompletedSale]  = useState(null);    // triggers receipt

  // Idempotency key – generated fresh each time we open the confirm dialog
  const idemKeyRef = useRef('');

  // ── Voice state ────────────────────────────────────────────────────────────
  const [voiceOpen, setVoiceOpen] = useState(false);
  useEffect(() => { if (startVoice) setVoiceOpen(true); }, [startVoice]);

  const {
    cartItems, addToCart, increment, decrement,
    removeItem, clearCart,
    discount, setDiscount,
    itemCount, subtotal, grandTotal,
  } = useCart();

  // ── Load categories once ──────────────────────────────────────────────────
  useEffect(() => {
    productsApi.categories()
      .then((r) => setCategories(r.data || []))
      .catch(() => {});
  }, []);

  // ── Load products (debounced) ─────────────────────────────────────────────
  const loadProducts = useCallback(async (q = '', cat = '') => {
    setLoading(true);
    setFetchError('');
    try {
      const res = await productsApi.list(q, cat);
      setProducts(res.data || []);
    } catch (err) {
      setFetchError(err.message || 'Failed to load products.');
      setProducts([]);
    } finally {
      setLoading(false);
    }
  }, []);

  // Initial load
  useEffect(() => { loadProducts(); }, [loadProducts]);

  // Debounced search + category filter
  useEffect(() => {
    const t = setTimeout(() => loadProducts(search, activeCategory), 280);
    return () => clearTimeout(t);
  }, [search, activeCategory, loadProducts]);

  // ── Discount guard ────────────────────────────────────────────────────────
  const handleDiscount = (e) => {
    const val = parseFloat(e.target.value);
    setDiscount(isNaN(val) || val < 0 ? 0 : val);
  };

  // ── Open confirm dialog (generate idempotency key) ────────────────────────
  const openConfirm = () => {
    if (cartItems.length === 0 || checkingOut) return;
    idemKeyRef.current = crypto.randomUUID();
    setCheckoutError('');
    setShowConfirm(true);
  };

  // ── Actual checkout ───────────────────────────────────────────────────────
  const handleCheckout = async () => {
    if (cartItems.length === 0 || checkingOut) return;
    setCheckoutError('');
    setCheckingOut(true);
    setShowConfirm(false);

    const payload = {
      items:           cartItems.map((i) => ({ product_id: i.id, quantity: i.qty })),
      customer_name:   customerName.trim() || null,
      discount:        Math.max(0, parseFloat(discount) || 0),
      payment_method:  paymentMethod,
      note:            note.trim() || null,
      idempotency_key: idemKeyRef.current,
    };

    try {
      const res = await salesApi.checkout(payload);
      setCompletedSale(res.data);
      clearCart();
      setCustomerName('');
      setNote('');
      setPaymentMethod('Cash');
      loadProducts(search, activeCategory);   // refresh stock
    } catch (err) {
      setCheckoutError(err.message || 'Checkout failed. Please try again.');
    } finally {
      setCheckingOut(false);
    }
  };

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <>
      <div className="billing-layout">

        {/* ══════════ LEFT PANE: Product Browser ══════════ */}
        <div className="billing-products">

          {/* Search + Voice bar */}
          <div className="billing-search-bar">
            <div className="search-box">
              <Search size={15} />
              <input
                type="text"
                placeholder="Search by name or SKU…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              {search && (
                <button className="clear-search" onClick={() => setSearch('')}>
                  <X size={13} />
                </button>
              )}
            </div>
            <button
              className={`voice-big-btn ${voiceOpen ? 'active' : ''}`}
              onClick={() => setVoiceOpen((v) => !v)}
              title="Voice Billing — say product names to add to cart"
            >
              {voiceOpen ? <MicOff size={16} /> : <Mic size={16} />}
              {voiceOpen ? 'Close Voice' : '🎤 Voice'}
            </button>
          </div>

          {/* Category chips */}
          {categories.length > 0 && (
            <div className="category-chips">
              <button
                className={`cat-chip ${activeCategory === '' ? 'active' : ''}`}
                onClick={() => setActiveCategory('')}
              >
                All
              </button>
              {categories.map((c) => (
                <button
                  key={c}
                  className={`cat-chip ${activeCategory === c ? 'active' : ''}`}
                  onClick={() => setActiveCategory(activeCategory === c ? '' : c)}
                >
                  <Tag size={10} />
                  {c}
                </button>
              ))}
            </div>
          )}

          {/* Voice panel */}
          {voiceOpen && (
            <VoiceBilling products={products} onCheckout={openConfirm} />
          )}

          {/* Error */}
          {fetchError && (
            <div className="alert error" style={{ margin: '0 0 10px' }}>
              <AlertCircle size={14} /> {fetchError}
              <button className="text-btn" onClick={() => loadProducts(search, activeCategory)}>
                <RefreshCw size={12} /> Retry
              </button>
            </div>
          )}

          {/* Product grid */}
          {loading ? (
            <div className="loading-grid">
              {[1, 2, 3, 4, 5, 6, 7, 8].map((i) => (
                <div key={i} className="skeleton-card small" />
              ))}
            </div>
          ) : products.length === 0 ? (
            <div className="empty-state small">
              <Package size={36} />
              <p>{search || activeCategory ? 'No products match your filter.' : 'No products in inventory.'}</p>
              {(search || activeCategory) && (
                <button className="btn-secondary" onClick={() => { setSearch(''); setActiveCategory(''); }}>
                  Clear filters
                </button>
              )}
            </div>
          ) : (
            <div className="billing-product-grid">
              {products.map((p) => {
                const inCart     = cartItems.find((i) => i.id === p.id);
                const outOfStock = p.quantity === 0;
                const maxReached = inCart && inCart.qty >= p.quantity;
                const lowStock   = p.quantity > 0 && p.quantity <= 5;

                return (
                  <button
                    key={p.id}
                    className={[
                      'billing-product-tile',
                      outOfStock  ? 'disabled'    : '',
                      inCart      ? 'in-cart'     : '',
                      maxReached  ? 'max-reached' : '',
                    ].join(' ').trim()}
                    onClick={() => !outOfStock && !maxReached && addToCart(p)}
                    disabled={outOfStock || maxReached}
                    title={
                      outOfStock  ? 'Out of stock'
                      : maxReached ? `Max stock: ${p.quantity}`
                      : `Add ${p.name}`
                    }
                  >
                    <Package size={18} className="tile-icon" />
                    <span className="tile-name">{p.name}</span>
                    {p.sku && <span className="tile-sku">{p.sku}</span>}
                    {p.category && <span className="tile-cat">{p.category}</span>}
                    <span className="tile-price">{fmt(p.price)}</span>
                    <span className={`tile-stock ${outOfStock ? 'out' : lowStock ? 'low' : 'ok'}`}>
                      {outOfStock ? '✗ Out' : lowStock ? `⚠ ${p.quantity} left` : `${p.quantity} in stock`}
                    </span>
                    {inCart && (
                      <span className="tile-in-cart">×{inCart.qty}</span>
                    )}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* ══════════ RIGHT PANE: Cart / Bill ══════════ */}
        <div className="billing-bill-panel">

          {/* Header */}
          <div className="bill-header">
            <h2><ShoppingBag size={17} /> Current Bill</h2>
            {itemCount > 0 && (
              <button className="cart-clear" onClick={clearCart}>
                <Trash2 size={13} /> Clear
              </button>
            )}
          </div>

          {/* Customer name */}
          <div className="bill-field-row">
            <User size={13} />
            <input
              className="customer-input"
              placeholder="Customer name (optional)"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
            />
          </div>

          {/* Bill items */}
          <div className="bill-items">
            {cartItems.length === 0 ? (
              <div className="cart-empty">
                <ShoppingCart size={30} />
                <p>Cart is empty</p>
                <span>Tap a product tile to add it</span>
              </div>
            ) : (
              cartItems.map((item) => {
                const liveProduct = products.find((p) => p.id === item.id);
                const stockLeft   = liveProduct?.quantity ?? null;
                const atMax       = stockLeft !== null && item.qty >= stockLeft;
                return (
                  <div key={item.id} className="bill-item">
                    <div className="bill-item-top">
                      <div>
                        <span className="bill-item-name">{item.name}</span>
                        {item.sku && <span className="bill-item-sku"> · {item.sku}</span>}
                      </div>
                      <span className="bill-item-total">{fmt(item.price * item.qty)}</span>
                    </div>
                    <div className="bill-item-bottom">
                      <button className="qty-btn" onClick={() => decrement(item.id)}>
                        <Minus size={11} />
                      </button>
                      <span className="qty-value">{item.qty}</span>
                      <button
                        className="qty-btn"
                        onClick={() => increment(item.id)}
                        disabled={atMax}
                        title={atMax ? `Max stock: ${stockLeft}` : ''}
                      >
                        <Plus size={11} />
                      </button>
                      <span className="unit-price">@ {fmt(item.price)}</span>
                      <button className="remove-btn" onClick={() => removeItem(item.id)}>
                        <Trash2 size={11} />
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Totals */}
          <div className="bill-totals">
            <div className="total-row">
              <span>Items ({itemCount})</span>
              <span>{fmt(subtotal)}</span>
            </div>

            {/* Discount */}
            <div className="discount-row">
              <label htmlFor="discount-input">Discount (₹)</label>
              <input
                id="discount-input"
                type="number"
                min="0"
                step="0.50"
                placeholder="0.00"
                value={discount || ''}
                onChange={handleDiscount}
                className="discount-input"
              />
            </div>

            {discount > 0 && (
              <div className="total-row discount-line">
                <span>Discount</span>
                <span>−{fmt(Math.min(discount, subtotal))}</span>
              </div>
            )}

            <div className="total-row grand">
              <span>Grand Total</span>
              <span>{fmt(grandTotal)}</span>
            </div>
          </div>

          {/* Payment method */}
          <div className="payment-method-row">
            <CreditCard size={13} />
            <span>Pay via:</span>
            <div className="payment-pills">
              {PAYMENT_METHODS.map(({ key, icon }) => (
                <button
                  key={key}
                  className={`payment-pill ${paymentMethod === key ? 'active' : ''}`}
                  onClick={() => setPaymentMethod(key)}
                >
                  {icon} {key}
                </button>
              ))}
            </div>
          </div>

          {/* Note */}
          <div className="bill-field-row" style={{ marginBottom: 8 }}>
            <FileText size={13} />
            <input
              className="customer-input"
              placeholder="Bill note (optional)"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </div>

          {/* Checkout error */}
          {checkoutError && (
            <div className="alert error small" style={{ margin: '0 0 8px' }}>
              <AlertCircle size={13} /> {checkoutError}
            </div>
          )}

          {/* Checkout button */}
          <button
            className={`checkout-btn ${(cartItems.length === 0 || checkingOut) ? 'disabled' : ''}`}
            onClick={openConfirm}
            disabled={cartItems.length === 0 || checkingOut}
          >
            {checkingOut
              ? <><RefreshCw size={15} className="spin" /> Processing…</>
              : <><CheckCircle size={15} /> Checkout · {fmt(grandTotal)}</>}
          </button>
        </div>
      </div>

      {/* ══════════ CONFIRM DIALOG ══════════ */}
      {showConfirm && (
        <div className="modal-overlay" onClick={() => setShowConfirm(false)}>
          <div className="confirm-dialog" onClick={(e) => e.stopPropagation()}>
            <h3><ShoppingBag size={18} /> Confirm Checkout</h3>

            <div className="confirm-summary">
              {cartItems.map((item) => (
                <div key={item.id} className="confirm-line">
                  <span>{item.name} ×{item.qty}</span>
                  <span>{fmt(item.price * item.qty)}</span>
                </div>
              ))}
              <div className="confirm-sep" />
              {discount > 0 && (
                <div className="confirm-line discount">
                  <span>Discount</span>
                  <span>−{fmt(Math.min(discount, subtotal))}</span>
                </div>
              )}
              <div className="confirm-line total">
                <span>Total</span>
                <span>{fmt(grandTotal)}</span>
              </div>
              <div className="confirm-line muted">
                <span>Payment</span>
                <span>{paymentMethod}</span>
              </div>
              {customerName && (
                <div className="confirm-line muted">
                  <span>Customer</span>
                  <span>{customerName}</span>
                </div>
              )}
            </div>

            <div className="confirm-actions">
              <button className="btn-secondary" onClick={() => setShowConfirm(false)}>
                Cancel
              </button>
              <button className="checkout-btn confirm-pay-btn" onClick={handleCheckout}>
                <CheckCircle size={15} /> Confirm Payment
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ══════════ RECEIPT MODAL ══════════ */}
      {completedSale && (
        <ReceiptModal
          sale={completedSale}
          onClose={() => setCompletedSale(null)}
        />
      )}
    </>
  );
}
