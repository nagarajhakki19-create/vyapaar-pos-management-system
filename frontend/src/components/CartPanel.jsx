/**
 * CartPanel.jsx — Persistent right-side billing / cart panel
 */
import { Trash2, Plus, Minus, ShoppingBag, Mic } from 'lucide-react';
import { useCart } from '../context/CartContext';

export default function CartPanel({ onNavigate }) {
  const { cartItems, increment, decrement, removeItem, clearCart, subtotal, grandTotal, itemCount } = useCart();

  const handleCheckout = () => {
    alert(`✅ Bill generated!\nTotal: ₹${grandTotal.toFixed(2)}\nThank you!`);
    clearCart();
  };

  return (
    <aside className="cart-panel">
      {/* Header */}
      <div className="cart-header">
        <div className="cart-title">
          <ShoppingBag size={18} />
          <span>Current Bill</span>
        </div>
        {itemCount > 0 && (
          <button className="cart-clear" onClick={clearCart} title="Clear cart">
            <Trash2 size={14} />
          </button>
        )}
      </div>

      {/* Voice Billing Button */}
      <button className="voice-billing-btn" onClick={() => onNavigate('billing')}>
        <Mic size={16} />
        <span>Voice Billing</span>
        <span className="voice-badge">BETA</span>
      </button>

      {/* Cart Items */}
      <div className="cart-items">
        {cartItems.length === 0 ? (
          <div className="cart-empty">
            <ShoppingBag size={36} />
            <p>Cart is empty</p>
            <span>Search and add products to begin billing</span>
          </div>
        ) : (
          cartItems.map((item) => (
            <div key={item.id} className="cart-item">
              <div className="cart-item-info">
                <span className="cart-item-name">{item.name}</span>
                <span className="cart-item-price">₹{(item.price * item.qty).toFixed(2)}</span>
              </div>
              <div className="cart-item-controls">
                <button className="qty-btn" onClick={() => decrement(item.id)}>
                  <Minus size={12} />
                </button>
                <span className="qty-value">{item.qty}</span>
                <button className="qty-btn" onClick={() => increment(item.id)}>
                  <Plus size={12} />
                </button>
                <span className="unit-price">@ ₹{item.price}</span>
                <button className="remove-btn" onClick={() => removeItem(item.id)}>
                  <Trash2 size={12} />
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Totals */}
      {cartItems.length > 0 && (
        <div className="cart-totals">
          <div className="total-row">
            <span>Subtotal ({itemCount} items)</span>
            <span>₹{subtotal.toFixed(2)}</span>
          </div>
          <div className="total-row">
            <span>Tax (0%)</span>
            <span>₹0.00</span>
          </div>
          <div className="total-row grand">
            <span>Grand Total</span>
            <span>₹{grandTotal.toFixed(2)}</span>
          </div>
          <button className="checkout-btn" onClick={handleCheckout}>
            Generate Bill  ₹{grandTotal.toFixed(2)}
          </button>
        </div>
      )}
    </aside>
  );
}
