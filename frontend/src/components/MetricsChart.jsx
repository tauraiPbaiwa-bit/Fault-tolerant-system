import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { useEffect, useState } from "react";

const MAX_POINTS = 40;

export function MetricsChart({ status }) {
  const [history, setHistory] = useState([]);

  useEffect(() => {
    if (!status) return;
    const { metrics, prediction } = status;
    const point = {
      time: new Date(metrics.timestamp * 1000).toLocaleTimeString(),
      cpu: metrics.cpu_util,
      mem: metrics.mem_util,
      responseTime: metrics.response_time_ms / 10,
      probability: prediction.probability * 100,
    };
    setHistory((prev) => [...prev, point].slice(-MAX_POINTS));
  }, [status]);

  return (
    <div className="h-[240px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={history}>
          <CartesianGrid stroke="#262b38" strokeDasharray="3 3" />
          <XAxis dataKey="time" tick={{ fill: "#8b92a3", fontSize: 10 }} />
          <YAxis domain={[0, 100]} tick={{ fill: "#8b92a3", fontSize: 10 }} />
          <Tooltip contentStyle={{ background: "#1b1f2a", border: "1px solid #262b38", fontSize: 12 }} />
          <Line type="monotone" dataKey="cpu" name="CPU %" stroke="#60a5fa" dot={false} strokeWidth={1.5} />
          <Line type="monotone" dataKey="mem" name="Memory %" stroke="#a78bfa" dot={false} strokeWidth={1.5} />
          <Line type="monotone" dataKey="responseTime" name="Response (ms/10)" stroke="#fbbf24" dot={false} strokeWidth={1.5} />
          <Line type="monotone" dataKey="probability" name="Failure Probability %" stroke="#f87171" dot={false} strokeWidth={2} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
