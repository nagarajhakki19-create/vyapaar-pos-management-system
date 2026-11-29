/**
 * CartContext.jsx — global cart state + discount
 */
import { createContext, useContext, useState, useCallback } from 'react';

const CartContext = createContext(null);

export function CartProvider({ children }) {
  const [cartItems, setCartItems] = useState([]);
  const [discount,  setDiscount]  = useState(0);    // flat INR discount

  const addToCart = useCallback((product) => {
    setCartItems((prev) => {
      const existing = prev.find((i) => i.id === product.id);
      if (existing) {
        return prev.map((i) =>
          i.id === product.id ? { ...i, qty: i.qty + 1 } : i
        );
      }
      return [...prev, { ...product, qty: 1 }];
    });
  }, []);

  const increment = useCallback((id) => {
    setCartItems((prev) =>
      prev.map((i) => (i.id === id ? { ...i, qty: i.qty + 1 } : i))
    );
  }, []);

  const decrement = useCallback((id) => {
    setCartItems((prev) =>
      prev
        .map((i) => (i.id === id ? { ...i, qty: i.qty - 1 } : i))
        .filter((i) => i.qty > 0)
    );
  }, []);

  const removeItem = useCallback((id) => {
    setCartItems((prev) => prev.filter((i) => i.id !== id));
  }, []);

  const clearCart = useCallback(() => {
    setCartItems([]);
    setDiscount(0);
  }, []);

  // Computed totals
  const itemCount  = cartItems.reduce((s, i) => s + i.qty, 0);
  const subtotal   = cartItems.reduce((s, i) => s + i.price * i.qty, 0);
  const safeDiscount = Math.min(Math.max(discount, 0), subtotal);
  const grandTotal = Math.max(subtotal - safeDiscount, 0);

  return (
    <CartContext.Provider
      value={{
        cartItems,
        discount,
        setDiscount,
        addToCart,
        increment,
        decrement,
        removeItem,
        clearCart,
        itemCount,
        subtotal,
        grandTotal,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error('useCart must be used inside <CartProvider>');
  return ctx;
}
