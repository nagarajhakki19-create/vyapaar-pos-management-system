/**
 * ReceiptModal.jsx — Printable receipt shown after a successful checkout
 */
import { useRef } from 'react';
import { X, Printer, CheckCircle } from 'lucide-react';

export default function ReceiptModal({ sale, onClose }) {
  const printRef = useRef(null);

  const handlePrint = () => {
    const content = printRef.current.innerHTML;
    const win = window.open('', '_blank', 'width=400,height=600');
    win.document.write(`
      <html><head><title>Receipt #${sale.id}</title>
      <style>
        body { font-family: 'Courier New', monospace; font-size: 13px;
               max-width: 360px; margin: 20px auto; color: #111; }
        h2   { text-align: center; font-size: 16px; margin: 0 0 4px; }
        .sub { text-align: center; font-size: 11px; color: #666; margin-bottom: 12px; }
        hr   { border: none; border-top: 1px dashed #999; margin: 8px 0; }
        table{ width: 100%; border-collapse: collapse; font-size: 12px; }
        td   { padding: 2px 0; vertical-align: top; }
        td:last-child { text-align: right; }
        .total-row td { font-weight: bold; font-size: 14px; border-top: 1px dashed #999; padding-top: 6px; }
        .footer { text-align: center; font-size: 11px; color: #666; margin-top: 12px; }
      </style></head><body>${content}</body></html>`);
    win.document.close();
    win.print();
  };

  const dateStr = new Date(sale.created_at).toLocaleString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal modal-receipt">
        {/* Header */}
        <div className="modal-header">
          <div className="receipt-success">
            <CheckCircle size={20} className="success-icon" />
            <span>Payment Successful!</span>
          </div>
          <button className="modal-close" onClick={onClose}><X size={18} /></button>
        </div>

        {/* Receipt body — also used for printing */}
        <div className="receipt-body" ref={printRef}>
          <h2>VyapaarVoice POS</h2>
          <p className="sub">Receipt #{sale.id} · {dateStr}</p>
          <hr />

          {sale.customer_name && (
            <p className="receipt-customer">Customer: <strong>{sale.customer_name}</strong></p>
          )}
          <p className="receipt-payment">Payment: <strong>{sale.payment_method || 'Cash'}</strong></p>
          <hr />

          {/* Line items */}
          <table>
            <thead>
              <tr>
                <td><strong>Item</strong></td>
                <td style={{textAlign:'center'}}><strong>Qty</strong></td>
                <td style={{textAlign:'right'}}><strong>Price</strong></td>
                <td style={{textAlign:'right'}}><strong>Total</strong></td>
              </tr>
            </thead>
            <tbody>
              {sale.items.map((item) => (
                <tr key={item.id}>
                  <td>
                    {item.product_name}
                    {item.product_sku && <span className="receipt-sku"> [{item.product_sku}]</span>}
                  </td>
                  <td style={{textAlign:'center'}}>{item.quantity}</td>
                  <td style={{textAlign:'right'}}>₹{item.unit_price.toFixed(2)}</td>
                  <td style={{textAlign:'right'}}>₹{item.line_total.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <hr />

          {/* Totals */}
          <table>
            <tbody>
              <tr>
                <td>Subtotal</td>
                <td style={{textAlign:'right'}}>₹{sale.subtotal.toFixed(2)}</td>
              </tr>
              {sale.discount > 0 && (
                <tr>
                  <td>Discount</td>
                  <td style={{textAlign:'right', color:'#10b981'}}>−₹{sale.discount.toFixed(2)}</td>
                </tr>
              )}
              <tr className="total-row">
                <td>TOTAL</td>
                <td style={{textAlign:'right'}}>₹{sale.total_amount.toFixed(2)}</td>
              </tr>
            </tbody>
          </table>
          <hr />

          {sale.note && <p className="receipt-note">Note: {sale.note}</p>}
          <p className="footer">Thank you for shopping! 🙏<br />Visit again!</p>
        </div>

        {/* Actions */}
        <div className="receipt-actions">
          <button className="secondary-btn" onClick={handlePrint}>
            <Printer size={15} /> Print Receipt
          </button>
          <button className="primary-btn" onClick={onClose}>
            New Bill
          </button>
        </div>
      </div>
    </div>
  );
}
