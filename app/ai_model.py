import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import pickle
import os

class CancerPredictor:
    """
    AI Model for Cancer Risk Prediction
    Uses Random Forest Classifier for multiple cancer types
    """
    
    def __init__(self):
        self.model = None
        self.scaler = None
        self.cancer_types = ['Breast', 'Lung', 'Colorectal', 'Prostate', 'Skin']
        self._initialize_model()
    
    def _initialize_model(self):
        """Initialize or load pre-trained model"""
        model_path = 'app/ml_models/cancer_model.pkl'
        
        if os.path.exists(model_path):
            with open(model_path, 'rb') as f:
                data = pickle.load(f)
                self.model = data['model']
                self.scaler = data['scaler']
        else:
            # Create a new model with default training
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42
            )
            self.scaler = StandardScaler()
            self._train_default_model()
    
    def _train_default_model(self):
        """Train with synthetic data for demonstration"""
        # Synthetic training data (replace with real data in production)
        np.random.seed(42)
        X_train = np.random.randn(1000, 12)
        y_train = np.random.randint(0, 4, 1000)  # Risk levels: 0-3
        
        X_scaled = self.scaler.fit_transform(X_train)
        self.model.fit(X_scaled, y_train)
    
    def predict_cancer_risk(self, features):
        """
        Predict cancer risk based on input features
        
        Parameters:
        - features: dict containing patient information
        
        Returns:
        - dict with risk_level, probability, and recommendations
        """
        # Extract and normalize features
        feature_vector = self._extract_features(features)
        
        # Scale features
        feature_scaled = self.scaler.transform([feature_vector])
        
        # Get prediction
        risk_score = self.model.predict(feature_scaled)[0]
        probabilities = self.model.predict_proba(feature_scaled)[0]
        
        # Convert to risk level
        risk_level, confidence = self._interpret_risk(risk_score, probabilities)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(risk_level, features)
        
        return {
            'risk_level': risk_level,
            'confidence': round(confidence * 100, 2),
            'risk_percentage': round(max(probabilities) * 100, 2),
            'recommendations': recommendations
        }
    
    def _extract_features(self, patient_data):
        """Convert patient data to feature vector"""
        # Feature extraction based on form inputs
        features = [
            int(patient_data.get('age', 30)),
            1 if patient_data.get('gender') == 'male' else 0,
            1 if patient_data.get('smoking', 'no') == 'yes' else 0,
            1 if patient_data.get('alcohol', 'no') == 'yes' else 0,
            1 if patient_data.get('family_history', 'no') == 'yes' else 0,
            float(patient_data.get('bmi', 25.0)),
            int(patient_data.get('exercise_frequency', 3)),
            1 if patient_data.get('chronic_disease', 'no') == 'yes' else 0,
            int(patient_data.get('stress_level', 5)),
            int(patient_data.get('sleep_hours', 7)),
            1 if patient_data.get('previous_cancer', 'no') == 'yes' else 0,
            self._encode_cancer_type(patient_data.get('cancer_type', 'Breast'))
        ]
        return features
    
    def _encode_cancer_type(self, cancer_type):
        """Encode cancer type as numeric"""
        try:
            return self.cancer_types.index(cancer_type)
        except ValueError:
            return 0
    
    def _interpret_risk(self, risk_score, probabilities):
        """Convert model output to risk level"""
        risk_levels = ['Low', 'Medium', 'High', 'Very High']
        confidence = max(probabilities)
        
        if risk_score < len(risk_levels):
            return risk_levels[risk_score], confidence
        else:
            return 'Medium', confidence
    
    def _generate_recommendations(self, risk_level, features):
        """Generate personalized recommendations"""
        recommendations = []
        
        if risk_level in ['High', 'Very High']:
            recommendations.append('Immediate consultation with oncologist recommended')
            recommendations.append('Schedule comprehensive screening tests')
        elif risk_level == 'Medium':
            recommendations.append('Regular health checkups every 6 months')
            recommendations.append('Consider lifestyle modifications')
        else:
            recommendations.append('Annual health screening recommended')
            recommendations.append('Maintain healthy lifestyle habits')
        
        # Lifestyle-specific recommendations
        if features.get('smoking') == 'yes':
            recommendations.append('Strongly advise smoking cessation program')
        
        if float(features.get('bmi', 25)) > 30:
            recommendations.append('Weight management and dietary consultation recommended')
        
        if int(features.get('exercise_frequency', 3)) < 2:
            recommendations.append('Increase physical activity to at least 3 times per week')
        
        return recommendations

# Global predictor instance
predictor = CancerPredictor()
