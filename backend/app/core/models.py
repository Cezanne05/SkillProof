"""Central model registration so SQLAlchemy mappers and Alembic metadata see every table."""

from app.modules.accounts import models as _accounts_models  # noqa: F401
from app.modules.assessments import models as _assessments_models  # noqa: F401
from app.modules.audit import models as _audit_models  # noqa: F401
from app.modules.credentials import models as _credentials_models  # noqa: F401
from app.modules.identity import models as _identity_models  # noqa: F401
from app.modules.jobs import models as _jobs_models  # noqa: F401
from app.modules.proofchain import models as _proofchain_models  # noqa: F401
from app.modules.skillbarter import models as _skillbarter_models  # noqa: F401
