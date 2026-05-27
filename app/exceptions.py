"""Custom exception types for the scoutiq application."""


class ScoutIQError(Exception):
    """Base exception for all scoutiq errors."""


class DataHandlerError(ScoutIQError):
    """Base exception for data handling errors."""


class DatasetNotFoundError(DataHandlerError):
    """Raised when the dataset file cannot be found."""


class DatasetFormatError(DataHandlerError):
    """Raised when the dataset contents are malformed."""


class DatasetReadError(DataHandlerError):
    """Raised when the dataset cannot be read from disk."""


class DatasetWriteError(DataHandlerError):
    """Raised when the dataset cannot be written to disk."""


class InvalidFilterCriteriaError(DataHandlerError):
    """Raised when filter criteria contain invalid fields."""


class InvalidUpdateFieldError(DataHandlerError):
    """Raised when update payloads contain invalid fields."""


class NoPlayerDataError(DataHandlerError):
    """Raised when an operation requires players but none are available."""


class PlayerNotFoundError(ScoutIQError):
    """Raised when a requested player cannot be found."""


class InvalidPositionError(ScoutIQError):
    """Raised when a position value is not recognized or allowed."""


class InvalidAttributeValueError(ScoutIQError):
    """Raised when an attribute value fails validation."""


class SquadLoaderError(ScoutIQError):
    """Base exception for squad loading errors."""


class SquadFileNotFoundError(SquadLoaderError):
    """Raised when the squad file cannot be found."""


class SquadPathNotFileError(SquadLoaderError):
    """Raised when the squad path is not a file."""


class SquadFileTypeError(SquadLoaderError):
    """Raised when the squad file extension is invalid."""


class SquadFileParseError(SquadLoaderError):
    """Raised when the squad file JSON cannot be parsed."""


class SquadFileReadError(SquadLoaderError):
    """Raised when the squad file cannot be read from disk."""


class SquadFileValidationError(SquadLoaderError):
    """Raised when the squad file contents fail validation."""


class SquadPresetNotFoundError(SquadLoaderError):
    """Raised when a tactic preset name is unknown."""


class SquadSelectionError(ScoutIQError):
    """Base exception for squad selection errors."""


class TacticValidationError(SquadSelectionError):
    """Raised when a tactic layout fails validation."""


class TemplateNotFoundError(SquadSelectionError):
    """Raised when a formation template cannot be found."""


class SquadAssignmentError(SquadSelectionError):
    """Raised when assigning a player to a slot fails."""


class SquadSaveError(SquadSelectionError):
    """Raised when saving a squad configuration fails."""


class CompareError(ScoutIQError):
    """Base exception for player and team comparison errors."""


class IncompleteSquadError(CompareError):
    """Raised when a squad has unfilled slots at the time of comparison."""


class UIError(ScoutIQError):
    """Base exception for UI-related errors."""


class UIDialogError(UIError):
    """Raised when a UI dialog cannot be prepared or configured."""


class UIImageError(UIError):
    """Raised when a UI image cannot be loaded or processed."""


class UIHelperError(UIError):
    """Base exception for UI helper utility errors."""


class UIHelperValueError(UIHelperError):
    """Raised when UI helper utilities receive invalid input."""
