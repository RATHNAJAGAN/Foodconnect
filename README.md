# 🍲 FoodConnect

## Smart Surplus Food Donation and Redistribution System

### 🌱 Save Food. Share Hope.

![Python](https://img.shields.io/badge/Python-3.13-blue)
![Flask](https://img.shields.io/badge/Flask-Backend-black)
![MySQL](https://img.shields.io/badge/MySQL-Database-orange)
![Railway](https://img.shields.io/badge/Railway-Cloud-purple)
![Project](https://img.shields.io/badge/Project-Social%20Impact-green)

## 🌐 Live Website

### [🚀 Launch FoodConnect](https://foodconnect-production-2714dc9a.up.railway.app)

Access FoodConnect from your mobile phone, laptop,
or tablet while the cloud hosting service is active.

## 📖 About the Project

FoodConnect is a smart web-based food donation and
redistribution system designed to reduce food wastage
and connect food donors, NGOs, and volunteers.

The platform supports location-based food discovery,
food donation management, volunteer assignment,
real-time GPS tracking, and delivery confirmation.

## 🎯 Objectives

- Reduce surplus food wastage.
- Support hunger reduction.
- Connect donors with verified NGOs.
- Enable location-based food redistribution.
- Provide real-time delivery tracking.
- Promote environmental sustainability.
- Improve transparency in food donation.

## ✨ Key Features

### 👤 Donor Module

- Registration and secure login
- Personalized dashboard
- Food donation with image upload
- Food quantity and expiry management
- GPS pickup location
- Donation history
- Donation status tracking

### 🏢 NGO Module

- NGO registration and login
- Administrator verification
- Nearby food discovery
- Accept available donations
- Volunteer assignment
- Delivery tracking
- Food delivery confirmation

### 🚴 Volunteer Module

- Volunteer registration and login
- Assigned delivery management
- Food pickup status updates
- Real-time GPS location sharing
- Delivery status management

### 🛡️ Administrator Module

- Secure administrator login
- User management overview
- NGO verification
- Platform statistics

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web framework |
| HTML5 | Frontend structure |
| CSS3 | User interface |
| JavaScript | Interactive functionality |
| MySQL | Database management |
| SQLAlchemy | Database ORM |
| Flask-Login | Authentication |
| Flask-SocketIO | Real-time communication |
| Leaflet.js | Interactive maps |
| OpenStreetMap | Map services |
| Gunicorn | Production server |
| Railway | Cloud hosting |
| GitHub | Version control |

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Food Donor] --> E[FoodConnect]
    B[NGO] --> E
    C[Volunteer] --> E
    D[Administrator] --> E
    E --> F[Flask Backend]
    F --> G[MySQL Database]
    F --> H[SocketIO]
    H --> I[Real-Time GPS Tracking]
    I --> J[Leaflet and OpenStreetMap]
```

## 🔄 Application Workflow

```mermaid
flowchart TD
    A[Donor Registers] --> B[Post Surplus Food]
    B --> C[Verified NGO Discovers Food]
    C --> D[NGO Accepts Donation]
    D --> E[Assign Volunteer]
    E --> F[Food Pickup]
    F --> G[Live GPS Tracking]
    G --> H[Food Delivery]
    H --> I[NGO Confirmation]
    I --> J[Donation Completed]
```

## 📂 Project Structure

```text
FoodConnect/
├── app.py
├── config.py
├── models.py
├── donations.py
├── tracking.py
├── wsgi.py
├── requirements.txt
├── README.md
├── .gitignore
├── templates/
└── static/
    ├── css/
    └── uploads/
```

## ⚙️ Local Installation

Clone the repository:

```bash
git clone https://github.com/RATHNAJAGAN/Foodconnect.git
cd Foodconnect
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate on Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a MySQL database named foodconnect.

Configure a local .env file with database credentials
and a secure secret key.

Run the application:

```bash
python app.py
```

Open http://localhost:5000

## 🔐 Security Features

- Password hashing
- Role-based access control
- Secure session management
- CSRF protection
- NGO verification
- Food image validation
- Environment-based credentials

## ☁️ Cloud Deployment

FoodConnect is hosted on Railway using a cloud-based
MySQL database.

- Public HTTPS website
- Mobile accessibility
- Cloud database integration
- Independent of the developer's laptop
- Production deployment using Gunicorn

## 🌍 Sustainable Development Goals

| SDG | Objective |
|---|---|
| SDG 2 | Zero Hunger |
| SDG 12 | Responsible Consumption and Production |
| SDG 17 | Partnerships for the Goals |

## 🔮 Future Enhancements

- AI-based food demand prediction
- Intelligent volunteer assignment
- Advanced analytics dashboard
- Route optimization
- Android mobile application
- Multilingual support
- Automated food expiry notifications

## 👨‍💻 Developer

**Rathna Jagan**

- B.Tech – Computer Science and Engineering
- Narsimha Reddy Engineering College
- GitHub: https://github.com/RATHNAJAGAN

## ⭐ Support

If you find this project useful, please consider
giving this repository a star.

---

### ❤️ Save Food. Share Hope. Build a Better Tomorrow.

**Technology for Social Impact and a Sustainable Future.**
