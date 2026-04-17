from pydantic import BaseModel


class BaseConfigurator(BaseModel, validate_assignment=True):
    @classmethod
    def from_examples(cls):
        kwargs = {}
        for name, field_info in cls.model_fields.items():
            if field_info.examples:
                try:
                    cls.model_validate({name: field_info.examples[0]})
                    kwargs[name] = field_info.examples[0]
                except Exception:
                    pass
        return cls(**kwargs)
