# 🌍 AeroVir – Software-Defined Virtual Air Quality Sensing and Multi-Hazard Intelligence System

## 📌 Project Overview

AeroVir is an AI-powered environmental monitoring and forecasting system designed to estimate air quality at geographic locations without relying solely on physical monitoring stations.

The project integrates Machine Learning, Deep Learning, environmental data analytics, and web technologies to provide air quality estimation, pollutant forecasting, and environmental hazard detection.

The system aims to address the limitations of conventional air quality monitoring infrastructure through intelligent, scalable, and data-driven virtual sensing.

## 🎯 Project Objectives

- Estimate air quality at geographic coordinates using virtual sensing.
- Forecast air quality and pollutant concentrations for the next 24–48 hours.
- Analyse historical environmental and meteorological data.
- Detect rainfall and cyclone-related anomalies.
- Compare the performance of Machine Learning and Deep Learning models.
- Provide environmental insights through an interactive web application.
- Reduce dependency on physical air quality monitoring stations.

## 🚀 Key Features

- **Virtual Air Quality Sensing:** Location-based air quality estimation.
- **AQI Forecasting:** Predict future air quality conditions.
- **Multi-Pollutant Analysis:** Analysis of nine air pollutants.
- **Multi-Hazard Intelligence:** Rainfall and cyclone anomaly detection.
- **Predictive Analytics:** Machine Learning and Deep Learning-based predictions.
- **Interactive Dashboard:** Visual representation of environmental information.
- **Large-Scale Data Processing:** Processing approximately 10–12 million data records.
- **Full-Stack Architecture:** Integration of frontend, backend, and predictive models.

## 🧠 Machine Learning & Deep Learning Models

| Model | Purpose |
|---|---|
| SGD Linear Regression | Large-scale pollutant concentration prediction |
| Logistic Regression | Classification |
| Decision Tree | Non-linear prediction and classification |
| Random Forest | Ensemble-based prediction |
| XGBoost | Gradient boosting-based prediction |
| NARX | Non-linear time-series forecasting |
| Bidirectional LSTM | Sequential and temporal pattern learning |
| Bidirectional GRU | Time-series forecasting |

## 🛠️ Technologies Used

### Programming & Data Processing

- Python
- JavaScript
- NumPy
- Pandas

### Machine Learning & Deep Learning

- Scikit-learn
- TensorFlow
- Keras
- XGBoost
- LSTM
- GRU
- NARX

### Application Development

- Frontend Development
- Backend Development
- REST API Integration
- Data Visualization

### Development Tools

- Google Colab
- Jupyter Notebook
- Visual Studio Code
- Git
- GitHub

## 📊 Dataset and Data Processing

The project involves approximately 10–12 million environmental data records covering nine air pollutants.

The data processing pipeline includes:

- Data cleaning and preprocessing
- Missing value handling
- Feature engineering
- Exploratory Data Analysis (EDA)
- Data normalization
- Chunk-based data processing
- Model training and evaluation

Out-of-core processing with a chunk size of 10,000 records was used to manage large datasets under computational memory constraints.

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Environmental and Meteorological Data] --> B[Data Preprocessing]
    B --> C[Feature Engineering]
    C --> D[Machine Learning Models]
    C --> E[Deep Learning Models]
    D --> F[Prediction and Forecasting]
    E --> F
    F --> G[Backend Services]
    G --> H[Interactive Frontend Dashboard]
    H --> I[Air Quality and Environmental Insights]
```

## 📂 Repository Structure

```text
Software-Defined-Virtual-Air-Quality-Sensing/
│
├── aerovir-frontend/     # Frontend application
├── aq-backend/           # Backend services
└── README.md             # Project documentation
```

## 📈 Model Evaluation

The models were evaluated using multiple performance metrics:

- R² Score (Coefficient of Determination)
- Mean Absolute Error (MAE)
- Mean Squared Error (MSE)
- Root Mean Squared Error (RMSE)
- Accuracy
- Precision
- Recall
- F1 Score

## 🔬 Experimental Results

- Linear Regression achieved the highest R² score for six out of nine pollutants in the evaluated experiments.
- Bidirectional LSTM and GRU demonstrated stronger predictive performance for pollutants such as NO, PM2.5, and PM10.
- Deep Learning models demonstrated the potential to capture complex temporal relationships in environmental data.
- Classification experiments identified class imbalance challenges for pollutants such as NH3 and SO2.
- Chunk-based processing enabled model training on large-scale datasets within limited computational resources.

## ⚙️ Getting Started

Clone the repository:

```bash
git clone https://github.com/AbhinavArora-svg/Software-Defined-Virtual-Air-Quality-Sensing.git
```

Navigate to the project directory:

```bash
cd Software-Defined-Virtual-Air-Quality-Sensing
```

### 1. Add your Gemini API key (kept secret)

Get a free key at <https://aistudio.google.com/apikey>, then put it in **`aq-backend/.env`**
(copy `aq-backend/.env.example` to `aq-backend/.env` if it doesn't exist):

```env
GEMINI_API_KEY=your-real-key-here
GEMINI_MODEL=gemini-flash-latest
JWT_SECRET=any-long-random-string
```

> 🔒 **The key never leaves the backend.** `.env` files are listed in `.gitignore`, so they are
> never committed. The browser only talks to `/api` on the backend, and the backend calls
> Gemini, so the key is never shipped to users. Never put the key in `aerovir-frontend/.env`:
> every `VITE_` variable there is readable in the browser.

### 2. Run the backend (FastAPI, port 8000)

```bash
cd aq-backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt   # add requirements-ml.txt for the TensorFlow GRU models (Python ≤ 3.12)
uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>

### 3. Run the frontend (React + Vite, port 5173)

```bash
cd aerovir-frontend
npm install
npm run dev
```

Open <http://localhost:5173>, register an account, and pick a location.
(If your backend runs on another port, start Vite with `BACKEND_URL=http://localhost:<port>`.)

## 🤖 How the Gemini prediction pipeline works

```mermaid
flowchart LR
    U[Coordinate / place] --> OM[Open-Meteo<br/>CAMS air quality + weather<br/>live, no key]
    OM --> B[CPCB AQI baseline<br/>now + 48h]
    OM --> G[Google Gemini<br/>virtual-sensor correction,<br/>forecast, hazards, advice]
    B --> G
    G --> V[Validation & clamping<br/>field-by-field fallback]
    B --> V
    V --> UI[Dashboard]
```

| Endpoint (login required) | What it does |
|---|---|
| `POST /api/v1/insights` | Live data + Gemini prediction: AQI, 7 pollutants, 48h forecast, rain/storm/cyclone risk, drivers, health advice |
| `POST /api/v1/ask` | Ask the Gemini health assistant a question about that location |
| `GET /api/v1/heatmap` | Live AQI on a 5×5 grid (~60 km) around the point |
| `GET /api/v1/geocode` | Search places by name |
| `GET /api/v1/ai-status` | Whether Gemini is configured (never reveals the key) |
| `POST /api/v1/predict` | Original GRU / linear pollutant models (needs TensorFlow) |

- Gemini's JSON reply is **never trusted blindly**. Every number is range-checked, and any missing or malformed field falls back to the live CAMS/CPCB value.
- Results are cached for 15 minutes per location (`INSIGHT_CACHE_TTL_S`) to save Gemini quota.
- If the key is missing, invalid or rate-limited, the app keeps working with the live CAMS/CPCB baseline and shows a warning banner.

## 🌱 Real-World Applications

- Smart city environmental monitoring
- Air pollution forecasting
- Public health awareness
- Environmental risk assessment
- Urban planning
- Disaster management
- Climate and environmental research
- Location-based environmental intelligence

## 🔮 Future Scope

- Integration with real-time satellite and IoT sensor data.
- GPU-accelerated model training and hyperparameter optimization.
- Improved spatial and temporal forecasting.
- Cloud-based deployment and scalable infrastructure.
- Real-time environmental alerts and notifications.
- Integration of additional environmental hazards.
- Expansion to wider geographical regions.

## 🎓 Academic Project

Developed as an engineering research project at Thapar Institute of Engineering and Technology, Patiala.

**Domain:** Artificial Intelligence, Machine Learning, Deep Learning, Environmental Intelligence and Full-Stack Development.

## 👨‍💻 Contributors

**Kashish Rana**

- GitHub: [kranaskt21-hash](https://github.com/kranaskt21-hash)
- Google Gemini AI prediction pipeline, live environmental data integration, AI health advisor, API-key security

**Abhinav Arora**: original project author

Computer Science and Engineering  
Thapar Institute of Engineering and Technology

- GitHub: [AbhinavArora-svg](https://github.com/AbhinavArora-svg)
- Original repository: [Software-Defined-Virtual-Air-Quality-Sensing](https://github.com/AbhinavArora-svg/Software-Defined-Virtual-Air-Quality-Sensing)

## ⭐ Support

If you find this project interesting or useful, consider giving this repository a star.

---

*Leveraging Artificial Intelligence for a smarter, healthier, and more sustainable environment.*
