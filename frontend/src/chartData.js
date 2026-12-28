export function tradeMarkers(trade) {
  return [
    {date:trade?.fill_date || trade?.entry_date, label:'Entry', color:'#087d73', price:trade?.fill},
    {date:trade?.exit_date, label:'Exit', color:'#b33d4d', price:trade?.last_or_exit}
  ].filter(marker => Boolean(marker.date));
}
