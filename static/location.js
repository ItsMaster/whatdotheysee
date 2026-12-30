// Fills the state list for the chosen country. The data is a static file so browsers can cache it.
const country = document.getElementById("country")
const state = document.getElementById("state")
let locations = {}

function showStates(selected = "") {
  const states = Object.entries(locations[country.value]?.states || {})
  const placeholder = country.value ? "All states and provinces" : "Choose a country first"
  state.replaceChildren(new Option(placeholder, ""))
  state.disabled = states.length === 0
  for (const [code, name] of states.sort((a, b) => a[1].localeCompare(b[1]))) {
    state.add(new Option(name, code, false, code === selected))
  }
}

country.addEventListener("change", () => showStates())
fetch("/static/locations.json")
  .then(response => response.json())
  .then(data => {
    locations = data
    showStates(state.dataset.selected)
  })
  .catch(() => {})
