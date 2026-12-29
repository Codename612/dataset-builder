from builder.search import search
from builder import sql_data_handler as SQL
from datasets import load_dataset
from builder.export import export, combine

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
    #SQL.save_datasets(datasets, "databases.db")
    choices = input("Numbers to download, e.g. 0,2,3 (Enter to skip): ")
    if choices:
        paths = []
        for c in choices.split(","):
            try:
                paths.extend(export(datasets[int(c)]))
            except Exception as e:
                print(f"Export of {c} failed: {e}")
        try:
            print("Saved:", combine(paths))
        except Exception as e:
            print(f"Combine failed: {e}")
