/**
 * ProductCard.jsx — Single product card shown in Products & Dashboard pages
 * Now shows SKU and category badges.
 */
import { Plus, Package, Tag } from 'lucide-react';
import { useCart } from '../context/CartContext';

export default function ProductCard({ product }) {
  const { addToCart, cartItems } = useCart();
  const inCart = cartItems.find((i) => i.id === product.id);

  const stockStatus =
    product.quantity === 0 ? 'out'
    : product.quantity <= 5 ? 'low'
    : 'ok';

  return (
    <div className={`product-card ${stockStatus === 'out' ? 'out-of-stock' : ''}`}>
      <div className="product-card-icon">
        <Package size={26} />
      </div>
      <div className="product-card-body">
        {/* Name + SKU */}
        <h3 className="product-name">{product.name}</h3>
        {product.sku && (
          <span className="sku-pill card-sku">{product.sku}</span>
        )}

        {/* Category */}
        {product.category && (
          <div className="card-category">
            <Tag size={11} />
            <span>{product.category}</span>
          </div>
        )}

        {/* Description */}
        {product.description && (
          <p className="product-desc">{product.description}</p>
        )}

        {/* Price */}
        <div className="product-meta">
          <span className="product-price">₹{product.price.toFixed(2)}</span>
          <span className="product-unit">/{product.unit || 'pcs'}</span>
        </div>

        {/* Footer: stock + add button */}
        <div className="product-footer">
          <span className={`stock-badge ${stockStatus}`}>
            {stockStatus === 'out'
              ? 'Out of Stock'
              : stockStatus === 'low'
              ? `Low: ${product.quantity} left`
              : `${product.quantity} in stock`}
          </span>
          <button
            className={`add-btn ${inCart ? 'in-cart' : ''} ${stockStatus === 'out' ? 'disabled' : ''}`}
            onClick={() => product.quantity > 0 && addToCart(product)}
            disabled={product.quantity === 0}
            title={inCart ? `${inCart.qty} in cart` : 'Add to cart'}
          >
            <Plus size={14} />
            {inCart ? `In Cart (${inCart.qty})` : 'Add'}
          </button>
        </div>
      </div>
    </div>
  );
}
