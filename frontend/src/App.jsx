import { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import DeviceList from './components/DeviceList';
import ReadingsChart from './components/ReadingsChart';
import LiveMonitor from './components/LiveMonitor';
import './App.css';

const API = import.meta.env.VITE_API_URL ?? '';
const LIVE_BUFFER = 120;

export default function App() {
  const [devices, setDevices] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [readings, setReadings] = useState([]);
  const [error, setError] = useState(null);
  const selectedIdRef = useRef(null);

  async function fetchReadings(id) {
    const r = await axios.get(`${API}/readings`, { params: { device_id: id, limit: 200 } });
    setReadings(r.data);
  }

  useEffect(() => {
    async function init() {
      try {
        await axios.get(`${API}/health`);
        const r = await axios.get(`${API}/devices`);
        setDevices(r.data);
        if (r.data.length > 0) selectDevice(r.data[0].id);
      } catch (err) {
        console.error('Initialization error:', err);
        setError(`Cannot connect to backend at ${API || 'relative path'}. Is it running on port 3001?`);
      }
    }

    init();

    const interval = setInterval(() => {
      if (selectedIdRef.current) fetchReadings(selectedIdRef.current);
    }, 5000);

    return () => clearInterval(interval);
  }, []);

  async function selectDevice(id) {
    selectedIdRef.current = id;
    setSelectedId(id);
    fetchReadings(id);
  }

  const deviceReadings = readings.filter(r => r.device_id === selectedId);
  const isWaiting = selectedId && deviceReadings.length === 0;

  return (
    <div className="app">
      <header className="app-header">
        <h1>Growroom Monitor</h1>
      </header>
      
      {error && (
        <div className="error-banner">
          <strong>Backend Error:</strong> {error}
        </div>
      )}
      

      <main className="app-main">
        <aside className="sidebar">
          <h2>Devices</h2>
          <DeviceList devices={devices} selectedId={selectedId} onSelect={selectDevice} />
        </aside>
        <section className="content">
          {selectedId ? (
            <>
              <h2>{selectedId}</h2>
              {isWaiting && (
                <div className="warning-banner">
                  Waiting for readings from <code>devices/{selectedId}/readings</code> or <code>growroom/soil/+/reading</code>...
                </div>
              )}
              <h3>Moisture History</h3>
              <ReadingsChart readings={deviceReadings} />
              <LiveMonitor deviceId={selectedId} liveReadings={deviceLiveReadings} />
            </>
          ) : (
            <p className="no-selection">Select a device to view data.</p>
          )}
        </section>
      </main>
    </div>
  );
}
