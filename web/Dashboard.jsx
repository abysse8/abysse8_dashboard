import React, { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';

const Dashboard = () => {
  const [readings, setReadings] = useState([]);
  const [predictions, setPredictions] = useState({});
  const [selectedSensor, setSelectedSensor] = useState('soil_1');
  const [windowSize, setWindowSize] = useState(10);
  const [processedData, setProcessedData] = useState([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const res = await fetch(`/api/readings?sensor=${selectedSensor}&limit=100`);
        const data = await res.json();
        // Reverse to chronological order for the chart
        setReadings(data.reverse());

        const predRes = await fetch('/api/predictions');
        const predData = await predRes.json();
        setPredictions(predData);
      } catch (err) {
        console.error("Error fetching data:", err);
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 5000);
    return () => clearInterval(interval);
  }, [selectedSensor]);

  useEffect(() => {
    if (readings.length === 0) return;

    // Signal processing: Moving Average
    let data = readings.map((r, i) => {
      const window = readings.slice(Math.max(0, i - windowSize + 1), i + 1);
      const avg = window.reduce((sum, curr) => sum + curr.value, 0) / window.length;
      
      // Variance
      const variance = window.reduce((sum, curr) => sum + Math.pow(curr.value - avg, 2), 0) / window.length;
      
      return {
        ...r,
        moving_avg: avg,
        variance: variance,
        time_label: new Date(r.received_at).toLocaleTimeString()
      };
    });

    // Add predictions if available
    if (predictions[selectedSensor]) {
      const lastReading = data[data.length - 1];
      const preds = predictions[selectedSensor].map(p => ({
        time_label: new Date(p.timestamp).toLocaleTimeString(),
        value: null, // Don't show in actual line
        predicted: p.value,
        is_prediction: true
      }));
      data = [...data, ...preds];
    }

    setProcessedData(data);
  }, [readings, predictions, selectedSensor, windowSize]);

  return (
    <div style={{ padding: '20px', fontFamily: 'sans-serif' }}>
      <h1>Soil Monitor Dashboard</h1>
      
      <div style={{ marginBottom: '20px' }}>
        <label>Sensor: </label>
        <select value={selectedSensor} onChange={(e) => setSelectedSensor(e.target.value)}>
          <option value="soil_1">Soil 1</option>
          <option value="soil_2">Soil 2</option>
          <option value="soil_3">Soil 3</option>
        </select>
        
        <label style={{ marginLeft: '20px' }}>MA Window: </label>
        <input type="number" value={windowSize} onChange={(e) => setWindowSize(parseInt(e.target.value))} />
      </div>

      <div style={{ height: '400px', width: '100%', marginBottom: '40px' }}>
        <ResponsiveContainer>
          <LineChart data={processedData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="time_label" />
            <YAxis />
            <Tooltip />
            <Legend />
            <Line type="monotone" dataKey="value" stroke="#8884d8" name="Actual" dot={false} />
            <Line type="monotone" dataKey="moving_avg" stroke="#82ca9d" name="Moving Avg" dot={false} strokeWidth={2} />
            <Line type="monotone" dataKey="predicted" stroke="#ff7300" name="Predicted" strokeDasharray="5 5" dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <h2>Recent Readings</h2>
      <table border="1" cellPadding="5" style={{ width: '100%', textAlign: 'left', borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            <th>Time</th>
            <th>Value</th>
            <th>Unit</th>
          </tr>
        </thead>
        <tbody>
          {[...readings].reverse().slice(0, 10).map((r, i) => (
            <tr key={i}>
              <td>{new Date(r.received_at).toLocaleString()}</td>
              <td>{r.value}</td>
              <td>{r.unit}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export default Dashboard;
