from src.modules.connections.crm.pasiflora.tools.get_items import instruction_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import instruction_function_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import instruction_get_specifications

# Объединение всех инструкций в один словарь
instructions = {
    "get_items": instruction_get_items,
    "get_bouquets": instruction_function_get_showcase,
    "get_specifications": instruction_get_specifications,
}