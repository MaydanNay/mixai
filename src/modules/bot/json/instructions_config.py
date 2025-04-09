from src.modules.connections.crm.pasiflora.tools.get_items import instruction_get_items
from src.modules.connections.crm.pasiflora.tools.get_showcase import instruction_function_get_showcase
from src.modules.connections.crm.pasiflora.tools.get_specifications import instruction_get_specifications
from src.modules.connections.crm.pasiflora.tools.order_data_collection import instruction_order_data_collection

# Объединение всех инструкций в один словарь
instructions = instruction_get_items + instruction_function_get_showcase + instruction_get_specifications + instruction_order_data_collection