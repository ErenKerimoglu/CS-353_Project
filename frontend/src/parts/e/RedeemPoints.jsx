// Loyalty points box used in Part C's payment step – OWNER: Part E (Part A placeholder with the final props).
//
//   <RedeemPoints tripIds={[1, 2]}          // trips of the booking
//                 total={2340}              // amount to pay before points (TRY)
//                 onChange={(r) => ...} />  // r = {membership_no, points, value} or null
//
// The placeholder renders nothing, so Part C's page works before Part E is merged.
export default function RedeemPoints({ tripIds = [], total = 0, onChange = () => {} }) {
  return null;
}
