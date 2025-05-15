import React, { useState, useEffect } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { Container, Alert } from 'react-bootstrap';
import NavBar from './components/NavBar';
import MBSSearchForm from './components/MBSSearchForm';
import MBSPricingResults from './components/MBSPricingResults';
import Login from './components/Login';
import { auth } from './services/auth';
import 'bootstrap/dist/css/bootstrap.min.css';
import './App.css';

// const REACT_APP_API_URL="http://localhost:8000"
const REACT_APP_API_URL="https://us-central1-eng-reactor-287421.cloudfunctions.net/mbs-server"

function App() {  +7
  // Authentication state
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [userEmail, setUserEmail] = useState('');
  const [loading, setLoading] = useState(true);

  // State for search form
  const [searchValues, setSearchValues] = useState({
    cusip: '36192UMD4',
    amount: 100,
    tradeConfig: 'D-D-0' // Default to Dealer to Dealer with reportingpartyside=1 (Buy)
  });

  // State for pricing results
  const [showResults, setShowResults] = useState(false);
  const [isPricing, setIsPricing] = useState(false);
  const [pricingResults, setPricingResults] = useState({
    cusip: '',
    predictedPrice: null,
    referenceFeatures: {},
    maturityDate: ''
  });
  
  // Trade configuration options based on the JSON data
  // Keep the keys as the actual values for easier server extraction
  // But display user-friendly text for the UI
  const tradeConfigOptions = [
    { key: 'D-D-0', text: 'Dealer → Dealer (Buy)' },
    { key: 'D-C-0', text: 'Dealer → Customer (Buy)' },
    { key: 'D-A-0', text: 'Dealer → Non-member Affiliate (Buy)' },
    { key: 'D-T-0', text: 'Dealer → ATS (Buy)' },
    { key: 'T-D-0', text: 'ATS → Dealer (Buy)' },
    { key: 'D-A-1', text: 'Dealer → Non-member Affiliate (Sell)' },
    { key: 'D-D-1', text: 'Dealer → Dealer (Sell)' },
    { key: 'D-C-1', text: 'Dealer → Customer (Sell)' }
  ];

  // Check auth state on component mount
  useEffect(() => {
    const unsubscribe = auth.onAuthStateChanged(user => {
      setIsLoggedIn(!!user);
      setUserEmail(user?.email || '');
      setLoading(false);
    });

    return unsubscribe;
  }, []);

  // Handle form submission
  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsPricing(true);
    setShowResults(false);
    
    try {
      // Parse the trade configuration
      const [reportingPartyType, counterpartyType, reportingPartySide] = searchValues.tradeConfig.split('-');
      
      // Get the current user's token
      const currentUser = auth.getCurrentUser();
      if (!currentUser) throw new Error("User not logged in");
      const token = await currentUser.getIdToken();
      
      const response = await fetch(REACT_APP_API_URL, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          cusip: searchValues.cusip,
          amount: parseFloat(searchValues.amount),
          reporting_party_type: reportingPartyType,
          counterparty_type: counterpartyType,
          reporting_party_side: reportingPartySide, // Already 0 or 1 from the key
          token: token    
        }),
      });
      
      if (!response.ok) {
        throw new Error(`API error: ${response.status}`);
      }
      
      const data = await response.json();
      setPricingResults({
        cusip: searchValues.cusip.toUpperCase(),
        predictedPrice: data.predicted_price,
        referenceFeatures: {
          agency: data.reference_features?.agency || '',
          program: data.reference_features?.program || '',
          coupon: data.reference_features?.coupon || '',
          wam: data.reference_features?.wam || '',
          wala: data.reference_features?.wala || '',
          issueDate: data.reference_features?.issue_date || ''
        },
        maturityDate: data.maturity_date || ''
      });
      
      setShowResults(true);
    } catch (error) {
      console.error('Error fetching price data:', error);
      // Add error handling state if needed
      alert('Error fetching price data. Please try again.');
    } finally {
      setIsPricing(false);
    }
  };

  // Handle logout
  const handleLogout = async () => {
    await auth.signOut();
  };

  // If still loading auth state, show loading indicator
  if (loading) {
    return (
      <div className="d-flex justify-content-center align-items-center vh-100">
        <div className="spinner-border text-primary" role="status">
          <span className="visually-hidden">Loading...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="app">
      <NavBar userEmail={userEmail} isLoggedIn={isLoggedIn} onLogout={handleLogout} />
      
      <Routes>
        <Route path="/login" element={
          isLoggedIn 
            ? <Navigate to="/" /> 
            : <Login onLoginSuccess={() => setIsLoggedIn(true)} />
        } />
        
        <Route path="/" element={
          isLoggedIn ? (
            <Container className="py-4">
              <div className="mb-4">
                <h1 className="mb-3" style={{ 
                  fontSize: '1.75rem', 
                  fontWeight: '700',
                  color: '#2d3748'
                }}>
                  MBS AI Pricing Engine
                </h1>
                <Alert variant="info" className="mb-4">
                  <strong>Demo Version:</strong> This is an MVP demonstration of the MBS AI Pricing Engine. 
                  Enter a CUSIP and trade amount to receive AI-generated pricing predictions.
                </Alert>
                
                <MBSSearchForm
                  searchValues={searchValues}
                  setSearchValues={setSearchValues}
                  tradeConfigOptions={tradeConfigOptions}
                  onSubmit={handleSubmit}
                  isPricing={isPricing}
                />
                
                {showResults && (
                  <MBSPricingResults
                    cusip={pricingResults.cusip}
                    isPriceHidden={!showResults}
                    predictedPrice={pricingResults.predictedPrice}
                    referenceFeatures={pricingResults.referenceFeatures}
                    maturityDate={pricingResults.maturityDate}
                  />
                )}
              </div>
            </Container>
          ) : (
            <Navigate to="/login" />
          )
        } />
      </Routes>
      
      <footer className="bg-light py-4 border-top mt-auto">
        <Container>
          <div className="text-center text-muted">
            <small>© 2025 ficc.ai - MBS AI Pricing Engine (Demo Version)</small>
          </div>
        </Container>
      </footer>
    </div>
  );
}

export default App;