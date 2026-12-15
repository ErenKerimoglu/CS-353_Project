// <CitySelect cities={["Ankara", ...]} value={city} onChange={(city) => ...} />
export default function CitySelect({ cities, value, onChange }) {
  // a city from the address bar stays visible while the list is still loading
  const options = value && !cities.includes(value) ? [value, ...cities] : cities;
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} required>
      <option value="">Choose a city</option>
      {options.map((c) => <option key={c} value={c}>{c}</option>)}
    </select>
  );
}
