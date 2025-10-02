const { jsPDF } = window.jspdf;

const socket = io("http://127.0.0.1:5000");
const ticketTable = document.getElementById("ticketTable");
const notification = document.getElementById("notification");
const downloadAllBtn = document.getElementById("downloadAllBtn");
const deleteAllBtn = document.getElementById("deleteAllBtn");

let tickets = [];

// Fetch existing tickets
async function loadTickets() {
  try {
    const response = await fetch("http://127.0.0.1:5000/tickets");
    tickets = await response.json();
    renderTickets();
  } catch (err) {
    console.error("Failed to fetch tickets:", err);
  }
}

// Render tickets with live progress bar
function renderTickets() {
  ticketTable.innerHTML = "";
  if (tickets.length === 0) {
    ticketTable.innerHTML = `<tr><td colspan="11">Waiting for tickets...</td></tr>`;
    return;
  }

  tickets.forEach(t => {
    // Map status → progress % and color
    let progress = 0;
    let progressColor = "#0078D7"; // default blue
    if (t.status === "New") { progress = 20; progressColor = "#d0e7ff"; }
    else if (t.status === "In Progress") { progress = 50; progressColor = "#fff4d0"; }
    else if (t.status === "Resolved") { progress = 80; progressColor = "#d0ffd6"; }
    else if (t.status === "Closed") { progress = 100; progressColor = "#ffe0e0"; }

    const statusClass = t.status.toLowerCase().replace(" ", "");

    ticketTable.innerHTML += `
      <tr class="status-${statusClass}">
        <td>${t.id}</td>
        <td>${t.name}</td>
        <td>${t.empid}</td>
        <td>${t.email}</td>
        <td>${t.category}</td>
        <td>${t.subcategory}</td>
        <td>${t.description}</td>
        <td>${t.location}</td>
        <td>
          ${t.status}<br>
          <progress value="${progress}" max="100" style="width:100px; accent-color: ${progressColor}; transition: width 0.5s;"></progress>
        </td>
        <td>${t.created_at}</td>
        <td>
          <button class="download-btn" onclick="downloadTicket(${t.id})">Download PDF</button>
          <button class="delete-btn" onclick="deleteTicket(${t.id})">Delete</button>
        </td>
      </tr>
    `;
  });
}

// Live socket updates for tickets
socket.on("ticket_update", ticket => {
  const index = tickets.findIndex(t => t.id === ticket.id);
  if (index !== -1) {
    tickets[index] = ticket; // update existing ticket
  } else {
    tickets.push(ticket); // add new ticket
  }
  renderTickets();
  notification.textContent = `Ticket updated: ${ticket.id}`;
  notification.style.display = "block";
  setTimeout(() => { notification.style.display = "none"; }, 4000);
});

// Download individual ticket
function downloadTicket(id) {
  const t = tickets.find(x => x.id === id);
  if (!t) return;
  const doc = new jsPDF();
  doc.setFontSize(16);
  doc.text(`Ticket #${t.id} Report`, 14, 20);
  const details = [
    ["Name", t.name],
    ["Employee ID", t.empid],
    ["Email", t.email],
    ["Category", t.category],
    ["Sub-category", t.subcategory],
    ["Description", t.description],
    ["Location", t.location],
    ["Status", t.status],
    ["Created At", t.created_at]
  ];
  doc.autoTable({ head: [["Field", "Value"]], body: details, startY: 30, styles: { fontSize: 12 } });
  doc.save(`Ticket_${t.id}.pdf`);
}

// Delete individual ticket
async function deleteTicket(id) {
  if (!confirm(`Are you sure you want to delete ticket #${id}?`)) return;
  try {
    await fetch(`http://127.0.0.1:5000/tickets/${id}`, { method: "DELETE" });
    tickets = tickets.filter(t => t.id !== id);
    renderTickets();
    alert(`Ticket #${id} deleted successfully.`);
  } catch (err) {
    console.error("Failed to delete ticket:", err);
    alert("Failed to delete ticket.");
  }
}

// Download all tickets
downloadAllBtn.addEventListener("click", () => {
  if (tickets.length === 0) { alert("No tickets to download."); return; }
  const doc = new jsPDF();
  doc.setFontSize(14);
  doc.text("All Tickets Report", 14, 20);
  const tableColumn = ["ID", "Name", "EmpID", "Email", "Category", "Subcategory", "Description", "Location", "Status", "Created At"];
  const tableRows = tickets.map(t => [t.id, t.name, t.empid, t.email, t.category, t.subcategory, t.description, t.location, t.status, t.created_at]);
  doc.autoTable({ head: [tableColumn], body: tableRows, startY: 30, styles: { fontSize: 10 } });
  doc.save("All_Tickets.pdf");
});

// Delete all tickets
deleteAllBtn.addEventListener("click", async () => {
  if (!confirm("Are you sure you want to delete ALL tickets?")) return;
  try {
    const response = await fetch("http://127.0.0.1:5000/tickets", { method: "DELETE" });
    const result = await response.json();
    tickets = [];
    renderTickets();
    alert(result.message);
  } catch (err) {
    console.error("Failed to delete all tickets:", err);
    alert("Failed to delete all tickets.");
  }
});

// Load tickets on page load
window.addEventListener("load", loadTickets);

