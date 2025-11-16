document.addEventListener('DOMContentLoaded', function() {
    // Enable tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Initialize DataTables if available
    const tables = document.querySelectorAll('.datatable');
    if (tables.length > 0) {
        tables.forEach(table => {
            new DataTable(table, {
                responsive: true,
                pageLength: 10,
                lengthMenu: [5, 10, 25, 50, 100],
                language: {
                    search: "_INPUT_",
                    searchPlaceholder: "Search...",
                }
            });
        });
    }
    
    // Initialize ChartJS if available
    const revenueChart = document.getElementById('revenue-chart');
    if (revenueChart) {
        const ctx = revenueChart.getContext('2d');
        
        // Get data from the chart element
        const chartData = JSON.parse(revenueChart.getAttribute('data-chart'));
        
        new Chart(ctx, {
            type: 'line',
            data: {
                labels: chartData.labels,
                datasets: [{
                    label: 'Revenue',
                    data: chartData.data,
                    backgroundColor: 'rgba(14, 76, 146, 0.2)',
                    borderColor: 'rgba(14, 76, 146, 1)',
                    borderWidth: 2,
                    tension: 0.4,
                    fill: true
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'top',
                    },
                    title: {
                        display: true,
                        text: 'Monthly Revenue'
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: function(value) {
                                return '$' + value;
                            }
                        }
                    }
                }
            }
        });
    }
    
    const bookingsChart = document.getElementById('bookings-chart');
    if (bookingsChart) {
        const ctx = bookingsChart.getContext('2d');
        
        // Get data from the chart element
        const chartData = JSON.parse(bookingsChart.getAttribute('data-chart'));
        
        new Chart(ctx, {
            type: 'bar',
            data: {
                labels: chartData.labels,
                datasets: [{
                    label: 'Bookings',
                    data: chartData.data,
                    backgroundColor: 'rgba(255, 107, 0, 0.7)',
                    borderColor: 'rgba(255, 107, 0, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'top',
                    },
                    title: {
                        display: true,
                        text: 'Monthly Bookings'
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            precision: 0
                        }
                    }
                }
            }
        });
    }
    
    const fareClassChart = document.getElementById('fare-class-chart');
    if (fareClassChart) {
        const ctx = fareClassChart.getContext('2d');
        
        // Get data from the chart element
        const chartData = JSON.parse(fareClassChart.getAttribute('data-chart'));
        
        new Chart(ctx, {
            type: 'pie',
            data: {
                labels: chartData.labels,
                datasets: [{
                    data: chartData.data,
                    backgroundColor: [
                        'rgba(14, 76, 146, 0.7)',
                        'rgba(255, 107, 0, 0.7)',
                        'rgba(40, 167, 69, 0.7)',
                        'rgba(23, 162, 184, 0.7)',
                        'rgba(108, 117, 125, 0.7)'
                    ],
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'right',
                    },
                    title: {
                        display: true,
                        text: 'Bookings by Fare Class'
                    }
                }
            }
        });
    }
    
    // Handle delete confirmation
    const deleteButtons = document.querySelectorAll('.btn-delete');
    deleteButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            if (!confirm('Are you sure you want to delete this item? This action cannot be undone.')) {
                e.preventDefault();
            }
        });
    });
    
    // Handle datetime inputs
    const datetimeInputs = document.querySelectorAll('input[type="datetime-local"]');
    datetimeInputs.forEach(input => {
        if (input) {
            // Set min date to today
            const now = new Date();
            const today = now.toISOString().slice(0, 16);
            input.setAttribute('min', today);
        }
    });
    
    // Handle flight form
    const flightForm = document.getElementById('flight-form');
    if (flightForm) {
        flightForm.addEventListener('submit', function(e) {
            const departureTime = new Date(document.getElementById('departure_time').value);
            const arrivalTime = new Date(document.getElementById('arrival_time').value);
            
            if (arrivalTime <= departureTime) {
                e.preventDefault();
                alert('Arrival time must be after departure time.');
            }
        });
    }
    
    // Handle fare class form
    const fareClassForm = document.getElementById('fare-class-form');
    if (fareClassForm) {
        fareClassForm.addEventListener('submit', function(e) {
            const priceMultiplier = parseFloat(document.getElementById('price_multiplier').value);
            
            if (priceMultiplier <= 0) {
                e.preventDefault();
                alert('Price multiplier must be greater than 0.');
            }
        });
    }
    
    // Handle flight fare form
    const flightFareForm = document.getElementById('flight-fare-form');
    if (flightFareForm) {
        flightFareForm.addEventListener('submit', function(e) {
            const price = parseFloat(document.getElementById('price').value);
            const seatsAllocated = parseInt(document.getElementById('seats_allocated').value);
            
            if (price <= 0) {
                e.preventDefault();
                alert('Price must be greater than 0.');
            }
            
            if (seatsAllocated <= 0) {
                e.preventDefault();
                alert('Seats allocated must be greater than 0.');
            }
        });
    }
    
    // Handle promotion form
    const promotionForm = document.getElementById('promotion-form');
    if (promotionForm) {
        promotionForm.addEventListener('submit', function(e) {
            const discountPercent = parseFloat(document.getElementById('discount_percent').value);
            const validFrom = new Date(document.getElementById('valid_from').value);
            const validTo = new Date(document.getElementById('valid_to').value);
            
            if (discountPercent <= 0 || discountPercent > 100) {
                e.preventDefault();
                alert('Discount percentage must be greater than 0 and not greater than 100.');
            }
            
            if (validTo <= validFrom) {
                e.preventDefault();
                alert('Valid to date must be after valid from date.');
            }
        });
    }
});
