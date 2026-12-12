#
# AUO-TRANSACTION-COMPILER - main.py
# J Wells - wellsjason543 at gmail dot com / jwellsuhhuh (Discord)
#

import csv
import os # for folder creation
from os.path import isfile
from datetime import datetime
import re # for keyword substitution, fiscal year user-input examination

# local dependencies
from money import Money
from keywordDicts import Dicts

class Helpers:
    @staticmethod
    def keywordSubstitution(string: str, substitutionDict: dict[str,str]): # substitute keywords
        for keyword in substitutionDict:
            # use re to find non-case-sensitive instances of keyword and substitute it
            insensitiveKeyword: re.Pattern = re.compile(re.escape(keyword), re.IGNORECASE)
            string = insensitiveKeyword.sub(substitutionDict[keyword], string)
        return string
    
    @staticmethod
    def removeDuplicateSubstrings(string: str, minimumSubstringLength: int): # recursively remove all duplicate substrings
        stringLength = len(string)

        # Check all substrings from large to small (25 chars smallest)
        for substringLength in range(stringLength // 2, minimumSubstringLength, -1): 
            for startIndex in range(stringLength - substringLength + 1):
                substring = string[startIndex : startIndex + substringLength]
                # Check if the substring appears more than once
                if 1 < string.count(substring):
                    # delete second occurrence of longest duplicate substring
                    firstEnd = string.find(substring) + len(substring)
                    secondStart = string.find(substring, firstEnd)
                    secondEnd = secondStart + len(substring)
                    string = string[:secondStart] + string[secondEnd:]
                    
                    # recursively find new duplicate substrings
                    return Helpers.removeDuplicateSubstrings(string, minimumSubstringLength)
        
        # all substrings checked and no duplicates
        return string

class Transaction:
    def __init__(self, transactionData: list):
        self.account: str = transactionData[0]
        self.amount: Money = Money(transactionData[15]) 
        self.date: datetime = Transaction.processDate(transactionData[17])
        self.itemName: str = Transaction.flattenItemName(transactionData[9])
        self.category: str = Transaction.determineCategory(transactionData[11], self.itemName, self.amount)
    
    def __repr__(self): # NOT ACTUAL REPR
        return f'Transaction({self.account},{self.date},{self.category},{self.itemName},{self.amount}'

    @staticmethod
    def processDate(rawDate: str) -> datetime:
        # remove timestamp
        cutoffIndex = rawDate.find(' ')
        date = rawDate[:cutoffIndex] if cutoffIndex != -1 else rawDate
        
        # convert to datetime
        month, day, year = date.split('/')
        return datetime(int(year),int(month),int(day))

    @staticmethod
    def flattenItemName(rawItemName: str) -> str:
        # flatten cashnet items to just say receipt number
        if rawItemName.startswith('ECOM'):
            receiptNumber = rawItemName.split('-')[5]
            return receiptNumber
        
        # flatten gift donations to just say donator's name
        if 'JA5' in rawItemName:
            itemName = rawItemName.split('^')[0] # only save donator's name
        else:
            itemName = rawItemName
        
        # remove repetitive keywords
        itemName = Helpers.keywordSubstitution(itemName, Dicts.itemKeywordSubstitutionDict)

        # strip leading and trailing whitespace
        itemName = itemName.strip()

        # remove duplicate substrings
        return Helpers.removeDuplicateSubstrings(itemName, 25) # 25 chars smallest substring to remove

    @staticmethod
    def determineCategory(TCCategory: str, itemName: str, amount: Money) -> str:
        # search for first category with TWO key phrase matches in item name
        for category in Dicts.categoryToKeywordsDict:
            occurrences = 0
            for keyword in Dicts.categoryToKeywordsDict[category]:
                if keyword in itemName.lower():
                    occurrences += 1
                    if 1 < occurrences: # = 2
                        return category
        
        # otherwise search for key phrase matches in tartan connect category
        for keyword in Dicts.TCCategoryToCategoryDict:
            if keyword in TCCategory.lower():
                return Dicts.TCCategoryToCategoryDict[keyword]

        # no key phrase found - apply default category
        if amount.inCents < 0: 
            return 'NO-CATEGORY' # default expense category
        else:
            return 'REVENUE' # default revenue category

def getFilename():
    while True:
        csvFilename = input('\nFinance Record CSV: ')
        print()

        if not csvFilename.endswith('.csv'): csvFilename += '.csv'
        if not isfile(csvFilename):
            # try searching private folder
            csvFilename = f'private/{csvFilename}'
            if not isfile(csvFilename):
                print('Invalid file name')
                continue
        
        return csvFilename 

def splitGiftAndAgency(allTransactions: list[Transaction]):
    agencyTransactions: list[Transaction] = []
    giftTransactions: list[Transaction] = []

    for transaction in allTransactions:
        if transaction.account == 'Agency Account':
            agencyTransactions.append(transaction)
        else:
            giftTransactions.append(transaction)
    
    return agencyTransactions, giftTransactions

def sortChronologically(transactions: list[Transaction]):
    # sort by "date" attribute in each Transaction object
    transactions.sort(key=lambda transaction: transaction.date)

# RUN IN PLACE
def convertDatetimesBackToStrings(data):
    for row in data:
        row[0] = row[0].strftime('%Y/%m/%d')

# RUN IN PLACE
def removeExceptions(transactions: list[Transaction]): 
    # find immediate transaction pairs that are equivalent and opposite to each other
    indexesToDelete = []
    index = 0
    while index < len(transactions)-1:
        if transactions[index].amount.inCents == -transactions[index+1].amount.inCents:
            indexesToDelete.extend([index, index+1])
            index += 2
        else:
            index += 1
    
    # delete in backwards order to avoid messing subsequent indexes
    indexesToDelete.reverse() 
    for index in indexesToDelete:
        del transactions[index]

# RUN IN PLACE
def appendBalances(transactions: list[Transaction]):
    balance = Money('0')
    for transaction in transactions:
        balance += transaction.amount
        transaction.balance = balance # create new attribute for the Transaction object

# RUN IN PLACE
def keepOnlyWantedFY(agencyTransactions: list[Transaction], giftTransactions: list[Transaction]):
    while True:
        fiscalYear = input('[Opt.] Input 2-digit fiscal year (FY) to show transactions from: ')
        if fiscalYear == '':
            return
        
        elif bool(re.fullmatch(r'\d{2}', fiscalYear)): # only 2 digits eg. '25'
            fiscalYear = 2000 + int(fiscalYear)
            for transactions in agencyTransactions, giftTransactions:
                # fiscal year starts the PREVIOUS YEAR July 24th
                purgeUntilDate = datetime(fiscalYear-1, 7, 24)
                purgeAfterDate = datetime(fiscalYear, 7, 23)

                # purge transactions before specified fiscal year
                while len(transactions) != 0 and transactions[0].date < purgeUntilDate:
                    del transactions[0]

                # purge transactions after specified fiscal year
                while len(transactions) != 0 and purgeAfterDate < transactions[-1].date:
                    transactions.pop()
            return

        else:
            print('Invalid response\n')

# creates /private/[dateTimeNow] folder and returns folder path
def createFolderInPrivate() -> str:
    dateTimeNow = datetime.today().strftime('%Y-%m-%d_%H-%M-%S')
    path = f'private/{dateTimeNow}'
    os.makedirs(path)
    return path

def exportFile(transactions: list[Transaction], filename: str, folderPath: str, categoryRecord=False):
    # unpack Transaction objects into lists
    data: list[list] = []
    if categoryRecord:
        for transaction in transactions:
            data.append([transaction.date.strftime('%Y/%m/%d'), 
                         transaction.itemName, 
                         transaction.amount.inDollars])
        headings = ['Date','Item Name','Amount']
    else:
        for transaction in transactions:
            data.append([transaction.date.strftime('%Y/%m/%d'), 
                         transaction.category,
                         transaction.itemName,
                         transaction.amount.inDollars,
                         transaction.balance.inDollars])
        headings = ['Date','Category','Item Name','Amount','Remaining Balance']

    print(data)
    # insert headings
    data.insert(0,headings)
    
    # create file and write csv data
    with open(f'{folderPath}/{filename}', 'w', encoding='utf-8', newline='') as file:
        csvWriter = csv.writer(file,delimiter=',')
        csvWriter.writerows(data)

def exportCategoryRecords(accountName: str, transactions: list[Transaction], path):
    categories: dict[str, list[Transaction]] = dict()
    for transaction in transactions:
        if transaction.category not in categories:
            categories[transaction.category] = [transaction]
        else:
            categories[transaction.category].append(transaction)
    
    for category in categories:
        exportFile(categories[category], f'{accountName}[{category}].txt', path, categoryRecord=True)

def main():
    # change working directory to location of script
    abspath = os.path.abspath(__file__)
    dname = os.path.dirname(abspath)
    os.chdir(dname)
    
    # parse the .csv from TartanConnect
    csvFilename = getFilename()
    with open(csvFilename, encoding='utf-8') as file:
        allTransactionData: list[list] = list(csv.reader(file))

    # create a list of Transaction objects using each row of the csv
    allTransactions: list[Transaction] = []
    for transactionData in allTransactionData[1:]:
        allTransactions.append(Transaction(transactionData))
    
    # split Agency and Gift transactions into separate lists
    agencyTransactions, giftTransactions = splitGiftAndAgency(allTransactions)
    
    # cleanup process for each account
    for transactions in agencyTransactions, giftTransactions:
        sortChronologically(transactions)
        removeExceptions(transactions) # delete immediate transaction pairs that are equivalent and opposite to each other
        appendBalances(transactions)
    
    # discard everything from previous years? user prompted
    keepOnlyWantedFY(agencyTransactions, giftTransactions)

    # export full accounting records
    path = createFolderInPrivate() # folder inside private folder to keep gitignored
    exportFile(agencyTransactions, 'agency.txt', path)
    exportFile(giftTransactions, 'gift.txt', path)

    # export category records
    exportCategoryRecords('agency', agencyTransactions, path)
    exportCategoryRecords('gift', giftTransactions, path)

if __name__ == '__main__':
    main()
