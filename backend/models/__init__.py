# Fighter must be imported before Prediction so the fighters table is registered
# in Base.metadata before Prediction's ForeignKey("fighters.id") is resolved.
from models.fighter import Fighter
from models.prediction import Prediction

__all__ = ["Fighter", "Prediction"]
