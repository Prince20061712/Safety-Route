"""Recurrent neural network (LSTM) model for spatio-temporal risk sequence modeling."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from src.utils.io_utils import ensure_dir, load_config, read_yaml
from src.utils.logger import get_logger

logger = get_logger(__name__)


def train_lstm(
    features_df: pd.DataFrame,
    config: Optional[Dict[str, Any]] = None,
    params_path: str = "configs/model_params.yaml",
) -> Optional[Any]:
    """Train a 2-layer LSTM spatio-temporal model.

    Logs a warning and gracefully skips if PyTorch is not installed.

    Args:
        features_df: Input DataFrame containing cell-level temporal sequences.
        config: Loaded configuration dictionary.
        params_path: Path to model parameters YAML.

    Returns:
        Trained PyTorch model instance or None if PyTorch is unavailable.
    """
    try:
        import torch
        import torch.nn as nn
        from torch.utils.data import DataLoader, TensorDataset
    except ImportError:
        logger.warning(
            "PyTorch is not installed in the environment. Skipping optional LSTM model training."
        )
        return None

    if config is None:
        config = load_config()

    models_dir = Path(config["paths"]["models_dir"])
    ensure_dir(models_dir)

    model_params_cfg = read_yaml(params_path)
    lstm_params = model_params_cfg.get("lstm", {})

    input_dim = int(lstm_params.get("input_dim", 7))
    hidden_dim = int(lstm_params.get("hidden_dim", 64))
    num_layers = int(lstm_params.get("num_layers", 2))
    learning_rate = float(lstm_params.get("learning_rate", 0.001))
    batch_size = int(lstm_params.get("batch_size", 64))
    epochs = int(lstm_params.get("epochs", 15))

    logger.info(
        f"Initializing LSTM model (layers={num_layers}, hidden_dim={hidden_dim}, epochs={epochs})..."
    )

    class RiskLSTM(nn.Module):
        def __init__(self, in_dim: int, h_dim: int, n_layers: int, out_dim: int = 1):
            super().__init__()
            self.lstm = nn.LSTM(
                in_dim,
                h_dim,
                num_layers=n_layers,
                batch_first=True,
                dropout=0.1 if n_layers > 1 else 0.0,
            )
            self.fc = nn.Linear(h_dim, out_dim)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            out, _ = self.lstm(x)
            # Take final time step
            last_step = out[:, -1, :]
            pred = torch.relu(self.fc(last_step))
            return pred

    # Construct synthetic/reshaped sequences from features DataFrame
    feature_cols = [
        c
        for c in [
            "road_length_m",
            "junction_count",
            "signal_count",
            "avg_speed_limit",
            "highway_ratio",
            "arterial_ratio",
            "residential_ratio",
        ]
        if c in features_df.columns
    ]

    if not feature_cols:
        logger.warning("No valid feature columns found for LSTM training. Skipping.")
        return None

    X_mat = features_df[feature_cols].values
    target_col = config.get("model", {}).get("target", "accident_count")
    y_mat = (
        features_df[target_col].values
        if target_col in features_df.columns
        else np.zeros(len(features_df))
    )

    # Reshape into pseudo sequence: [batch_size, sequence_length=1, num_features]
    seq_len = 1
    X_seq = np.expand_dims(X_mat, axis=1)
    y_seq = np.expand_dims(y_mat, axis=1)

    X_tensor = torch.tensor(X_seq, dtype=torch.float32)
    y_tensor = torch.tensor(y_seq, dtype=torch.float32)

    dataset = TensorDataset(X_tensor, y_tensor)
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True)

    model = RiskLSTM(
        in_dim=X_mat.shape[1],
        h_dim=hidden_dim,
        n_layers=num_layers,
        out_dim=1,
    )
    criterion = nn.PoissonNLLLoss(log_input=False)
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)

    model.train()
    for epoch in range(1, epochs + 1):
        total_loss = 0.0
        for batch_x, batch_y in loader:
            optimizer.zero_grad()
            preds = model(batch_x)
            loss = criterion(preds, batch_y)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(batch_x)

        avg_loss = total_loss / len(dataset)
        if epoch % 5 == 0 or epoch == epochs:
            logger.info(f"LSTM Epoch {epoch}/{epochs} - Loss: {avg_loss:.4f}")

    # Save model checkpoint
    model_path = models_dir / "lstm_risk_v1.pt"
    torch.save(model.state_dict(), model_path)
    logger.info(f"Saved PyTorch LSTM model weights to {model_path}")
    return model
