from search import search
import sql_data_handler as SQL
from datasets import load_dataset


while True:
    keyword = input("Enter keyword: ")
    if keyword == 'exit':
        break
    limit = int(input("Enter limit: "))
    print("Searching sources")
    datasets, errors = search(keyword=keyword, limit=limit)
    print(f"Found {len(datasets)} datasets")
    print(f"Encountered {len(errors)} errors:")
    for error in errors:
        print(error)
    for dataset in datasets:
        print(f"{dataset['name']}: {dataset['url']}")
    SQL.save_datasets(datasets, "databases.db")
    index= int(input())
    try:
        data = load_dataset(datasets[index]["name"], split="train", streaming=True)
        print(list(data.take(5)))
    except Exception as e:
        print(f"Couldn't load {datasets[index]['name']}: {e}")
